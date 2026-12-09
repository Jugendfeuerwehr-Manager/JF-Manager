"""Prüfberichte (PDF) eines Dienstleisters übernehmen: Text auslesen, Barcodes den Stücken zuordnen.

Text: mit ``pypdf``, falls installiert; sonst ein einfacher eingebauter Leser für Text-PDFs (Flate-Streams, Text in
Klammern/Hex). Gescannte PDFs (nur Bilder) enthalten keinen Text - dann bleibt die Eingabe der Codes von Hand.

Zuordnung: Wörter aus dem Text gegen Barcode, Barcode 2 und Inventarnummer der sichtbaren Stücke (wahlweise nur einer
Gerätegruppe). Zu jedem Treffer die Zeile aus dem Bericht als Kontext und ein Ergebnis-Vorschlag.
"""

import contextlib
import re
import zlib

from django.db.models import Q

TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9\-./]{2,}[A-Za-z0-9]")
# Wörter in der Zeile eines Stücks, die auf Mängel deuten (Vorschlag „Mängel“, entscheidet der Mensch)
FAILED_HINTS = re.compile(
    r"n\.?\s?i\.?\s?o\.?|nicht\s+(i\.?\s?o|in\s+ordnung|bestanden)|defekt|mangel|mängel|aussonder|reparatur|"
    r"nicht\s+bestanden|ausgemustert",
    re.IGNORECASE,
)
MIN_CODE = 4


def extract_text(data: bytes) -> str:
    try:
        from io import BytesIO

        from pypdf import PdfReader

        reader = PdfReader(BytesIO(data))
        return "\n".join((page.extract_text() or "") for page in reader.pages)
    except ImportError:
        return _simple_extract(data)
    except Exception:  # beschädigtes PDF: einfacher Leser versucht es trotzdem
        return _simple_extract(data)


_STREAM = re.compile(rb"stream\r?\n(.*?)\r?\nendstream", re.DOTALL)
_TEXT_OPS = re.compile(rb"\((?:\\.|[^\\)])*\)|<[0-9A-Fa-f\s]+>|\bT\*|\bTd\b|\bTD\b|\bET\b|'|\"", re.DOTALL)


def _unescape(raw: bytes) -> str:
    out = bytearray()
    i = 0
    while i < len(raw):
        c = raw[i]
        if c == 0x5C and i + 1 < len(raw):  # Backslash
            n = raw[i + 1]
            mapping = {ord("n"): 10, ord("r"): 13, ord("t"): 9, ord("b"): 8, ord("f"): 12}
            if n in mapping:
                out.append(mapping[n])
                i += 2
            elif 0x30 <= n <= 0x37:
                digits = re.match(rb"[0-7]{1,3}", raw[i + 1 : i + 4]).group(0)
                out.append(int(digits, 8) & 0xFF)
                i += 1 + len(digits)
            else:
                out.append(n)
                i += 2
        else:
            out.append(c)
            i += 1
    return out.decode("latin-1")


def _simple_extract(data: bytes) -> str:
    lines = []
    for match in _STREAM.finditer(data):
        chunk = match.group(1)
        with contextlib.suppress(zlib.error):  # unkomprimierte Streams bleiben, wie sie sind
            chunk = zlib.decompress(chunk)
        if b"BT" not in chunk:
            continue
        line = []
        for token in _TEXT_OPS.finditer(chunk):
            value = token.group(0)
            if value.startswith(b"("):
                line.append(_unescape(value[1:-1]))
            elif value.startswith(b"<"):
                hexdigits = re.sub(rb"\s", b"", value[1:-1])
                try:
                    raw = bytes.fromhex(hexdigits.decode())
                except ValueError:
                    continue
                if len(raw) % 2 == 0 and raw[::2].count(0) == len(raw) // 2:
                    line.append(raw[1::2].decode("latin-1"))  # 2-Byte-Text mit ASCII-Zeichen
                else:
                    line.append(raw.decode("latin-1"))
            elif line:
                lines.append("".join(line))
                line = []
        if line:
            lines.append("".join(line))
    return "\n".join(lines)


DATE = re.compile(r"\b(\d{1,2})\.(\d{1,2})\.(\d{4}|\d{2})\b")


def report_date(text: str, today):
    """Vorschlag für das Prüfdatum: erstes gültiges Datum im Bericht, das nicht in der Zukunft liegt."""
    from datetime import date

    for day, month, year in DATE.findall(text or ""):
        year_value = int(year) + (2000 if len(year) == 2 else 0)
        try:
            found = date(year_value, int(month), int(day))
        except ValueError:
            continue
        if found <= today and (today - found).days < 400:
            return found
    return None


def candidate_codes(text: str):
    """Mögliche Codes mit der Zeile, in der sie stehen (erste Fundstelle)."""
    found = {}
    for line in text.splitlines():
        clean = line.strip()
        if not clean:
            continue
        for token in TOKEN.findall(clean):
            key = token.upper()
            if len(key) >= MIN_CODE and key not in found:
                found[key] = clean[:200]
    return found


def match(text_or_codes, assets_qs):
    """Codes → Stücke. ``text_or_codes``: Berichtstext oder Liste einzelner Codes (Eingabe von Hand)."""
    if isinstance(text_or_codes, str):
        candidates = candidate_codes(text_or_codes)
    else:
        candidates = {str(code).strip().upper(): "" for code in text_or_codes if str(code).strip()}
    if not candidates:
        return [], []
    keys = list(candidates)
    by_code = {}
    for asset in assets_qs.filter(
        Q(barcode__in=keys) | Q(barcode2__in=keys) | Q(inventory_number__in=keys)
    ).select_related("group", "member", "vehicle"):
        for field in ("barcode", "barcode2", "inventory_number"):
            value = (getattr(asset, field) or "").upper()
            if value in candidates:
                by_code.setdefault(value, asset)
    matches, seen = [], set()
    for code, line in candidates.items():
        asset = by_code.get(code)
        if asset is None or asset.pk in seen:
            continue
        seen.add(asset.pk)
        matches.append({"code": code, "line": line, "asset": asset, "suggest_failed": bool(FAILED_HINTS.search(line))})
    # Nicht zugeordnet: nur, was wie ein Barcode aussieht (lange Ziffernfolge), sonst wäre es jedes Wort im Bericht
    unknown = [
        {"code": code, "line": line}
        for code, line in candidates.items()
        if code not in by_code and code.isdigit() and len(code) >= 7
    ]
    return matches, unknown[:50]
