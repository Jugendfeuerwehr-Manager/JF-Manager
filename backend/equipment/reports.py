"""Prüfberichte (PDF) eines Dienstleisters übernehmen: Text auslesen, Barcodes den Stücken zuordnen.

Text: mit ``pypdf``, falls installiert; sonst ein einfacher eingebauter Leser für Text-PDFs (Flate-Streams, Text in
Klammern/Hex). Gescannte PDFs (nur Bilder) enthalten keinen Text - dann bleibt die Eingabe der Codes von Hand.

Zuordnung: Wörter aus dem Text gegen Barcode, Barcode 2 und Inventarnummer der sichtbaren Stücke (wahlweise nur einer
Gerätegruppe). Zu jedem Treffer die Zeile aus dem Bericht als Kontext und ein Ergebnis-Vorschlag.
"""

import contextlib
import re
import zlib

# Codes im Bericht: Trennung an allem außer Buchstaben/Ziffern („31024501/13511“ → zwei Codes)
WORD = re.compile(r"[A-Za-z0-9]+")
# Hinweise in einem Stück-Block, die auf Mängel deuten (Vorschlag „Mängel“, entscheidet der Mensch)
FAILED_HINTS = re.compile(
    r"\bn\.\s?i\.\s?o\.?|\bnio\b|nicht\s+(i\.\s?o|in\s+ordnung|bestanden)|defekt|mängel|\bmangel\b|aussonder|ausgemustert",
    re.IGNORECASE,
)
LIMITED_HINTS = re.compile(r"i\.\s?o\.\s?m\.\s?e", re.IGNORECASE)
RESULT = re.compile(r"Ergebnis:\s*(.+?)\s*$", re.IGNORECASE)
WASH = re.compile(r"wasch|wäsch|reinig", re.IGNORECASE)
MIN_CODE = 4
# Nummern mit Beschriftung (Kunden-, Projekt-, Berichts-, Telefonnummer …) sind keine Stück-Codes
LABELLED = re.compile(r"\b(?:nr|nummer|no|tel|telefon|fax|plz|kd|ust|iban|ean|gtin|id)\.?\s*:?\s*(\d+)", re.IGNORECASE)


def _legend(line: str) -> bool:
    """Legende im Seitenfuß („i.O. - In Ordnung | … | N.i.O. - Nicht in Ordnung“) - nie als Ergebnis werten."""
    return line.count("|") >= 2 or ("in ordnung" in line.lower() and "nicht in ordnung" in line.lower())


def extract_text(data: bytes) -> str:
    try:
        from io import BytesIO

        from pypdf import PdfReader

        reader = PdfReader(BytesIO(data))
        pages = []
        for page in reader.pages:
            try:  # Layout-Modus hält Tabellenspalten auseinander (sonst klebt „2018“ an der Seriennummer)
                text = page.extract_text(extraction_mode="layout") or ""
            except Exception:
                text = page.extract_text() or ""
            pages.append("\n".join(re.sub(r"\s{2,}", "  ", line).strip() for line in text.splitlines() if line.strip()))
        return "\n".join(pages)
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


CODE_FIELDS = ("barcode", "barcode2", "inventory_number")


def _code_index(assets_qs):
    """Alle Codes der infrage kommenden Stücke → Stück (Barcode, Barcode 2, Inventarnummer)."""
    index = {}
    for asset in assets_qs.select_related("group", "member", "vehicle"):
        for field in CODE_FIELDS:
            value = (getattr(asset, field) or "").strip().upper()
            if len(value) >= MIN_CODE:
                index.setdefault(value, asset)
    return index


def _block_facts(lines):
    """Was ein Stück-Block (Zeilen bis zum nächsten erkannten Stück) über das Ergebnis sagt - berichtsunabhängig."""
    relevant = [line for line in lines if not _legend(line)]
    text = "\n".join(relevant)
    results = {}
    for line in relevant:
        found = RESULT.search(line)
        if found:
            label = found.group(1).strip().rstrip(".")[:30]
            results[label] = results.get(label, 0) + 1
    summary = ", ".join(f"{n}× {label}" for label, n in sorted(results.items(), key=lambda kv: -kv[1]))
    return {
        "suggest_failed": bool(FAILED_HINTS.search(text)),
        "limited": bool(LIMITED_HINTS.search(text)),
        "mentions_wash": bool(WASH.search(text)),
        "summary": summary,
        "text": text,
    }


def match(text_or_codes, assets_qs):
    """Codes → Stücke.

    ``text_or_codes`` ist der Berichtstext oder eine Liste von Hand eingegebener Codes. Im Bericht wird rückwärts
    gesucht: die eigenen Codes der Stücke als ganze Wörter (getrennt an Leerzeichen, „/“, Satzzeichen). So funktioniert
    es mit jedem Berichtsaufbau. Zu jedem Stück gehört der Text bis zum nächsten erkannten Stück (Block).
    """
    index = _code_index(assets_qs)
    if not isinstance(text_or_codes, str):
        matches, unknown, seen = [], [], set()
        for raw in text_or_codes:
            code = str(raw).strip().upper()
            asset = index.get(code)
            if asset is None:
                if code:
                    unknown.append({"code": code, "line": ""})
            elif asset.pk not in seen:
                seen.add(asset.pk)
                matches.append(
                    {
                        "code": code,
                        "line": "",
                        "asset": asset,
                        "suggest_failed": False,
                        "limited": False,
                        "mentions_wash": False,
                        "summary": "",
                        "holder_mismatch": "",
                    }
                )
        return matches, unknown

    lines = [line for line in text_or_codes.splitlines() if line.strip()]
    hits = []  # (Zeile, Code, Stück) - je Stück die erste Fundstelle
    seen = set()
    for number, line in enumerate(lines):
        for word in WORD.findall(line):
            asset = index.get(word.upper())
            if asset is not None and asset.pk not in seen:
                seen.add(asset.pk)
                hits.append((number, word.upper(), asset))
    matches = []
    for position, (start, code, asset) in enumerate(hits):
        end = hits[position + 1][0] if position + 1 < len(hits) else len(lines)
        block = lines[start : max(end, start + 1)]
        facts = _block_facts(block)
        holder = ""
        if asset.member_id and asset.member.lastname and asset.member.lastname.lower() not in facts["text"].lower():
            holder = asset.member.get_full_name()
        matches.append(
            {
                "code": code,
                "line": "  ·  ".join(block[:3])[:240],
                "asset": asset,
                "suggest_failed": facts["suggest_failed"],
                "limited": facts["limited"],
                "mentions_wash": facts["mentions_wash"],
                "summary": facts["summary"],
                "holder_mismatch": holder,
            }
        )
    # Nicht zugeordnet: lange Ziffernfolgen (Barcode-artig) in Zeilen ohne erkanntes Stück; beschriftete Nummern
    # (EAN, ID, Kunden-/Projekt-Nr. …) gehören zu anderen Angaben und bleiben außen vor.
    hit_lines = {start for start, _, _ in hits}
    unknown, reported = [], set()
    for number, line in enumerate(lines):
        if number in hit_lines or _legend(line):
            continue
        labelled = {m.group(1) for m in LABELLED.finditer(line)}  # „Projekt Nr.: 8590037“ ist kein Stück
        codes = [
            w
            for w in WORD.findall(line)
            if w.isdigit() and len(w) >= 7 and w.upper() not in index and w not in labelled
        ]
        if codes and not any(c in reported for c in codes):
            reported.update(codes)
            unknown.append({"code": " / ".join(codes), "line": line[:200]})
    return matches, unknown[:50]
