"""Renders the example templates and their results for the handbook (issue #71).

Usage: python scripts/docs/render_document_examples.py <output directory>
Needs LibreOffice (soffice) and pdftoppm. Uses invented people only; no database is read.
"""

import io
import os
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2] / "backend"
sys.path.insert(0, str(BACKEND))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "jf_manager_backend.settings")

import django  # noqa: E402

django.setup()

from django.core.files.base import ContentFile  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

from documents.services.generation import generate  # noqa: E402
from documents.services.photos import Photo  # noqa: E402
from documents.services.samples import SAMPLES, build_sample  # noqa: E402


def portrait():
    """A drawn person, clearly not a photo of anyone."""
    image = Image.new("RGB", (900, 1200), "#bfdbfe")
    draw = ImageDraw.Draw(image)
    draw.ellipse((60, 820, 840, 1700), fill="#1e3a5f")
    draw.rectangle((385, 700, 515, 880), fill="#e8b894")
    draw.ellipse((235, 170, 665, 640), fill="#7c4a21")
    draw.ellipse((265, 260, 635, 780), fill="#f1c9a5")
    draw.pieslice((255, 200, 645, 620), 180, 360, fill="#7c4a21")
    for x in (375, 525):
        draw.ellipse((x - 18, 500, x + 18, 536), fill="#1f2937")
    draw.arc((370, 540, 530, 680), 20, 160, fill="#9f3a2f", width=12)
    output = io.BytesIO()
    image.save(output, "JPEG", quality=92)
    return output.getvalue()


def member(number, first_name, last_name, birthday, photo, qualifications, text):
    return {
        "vorname": first_name,
        "nachname": last_name,
        "geburtsdatum": birthday,
        "strasse": "Lindenweg 4",
        "plz": "12345",
        "ort": "Musterstadt",
        "eingetreten": "01.09.2024",
        "gruppen": "Gruppe B",
        "abteilungen": "Jugendfeuerwehr Musterstadt-Mitte",
        "datum": "24.12.2026",
        "qualifikationen": qualifications,
        "jahr": "2026",
        "widmung": text,
        "foto": Photo(number, ContentFile(photo) if photo else None),
    }


def main(target):
    target.mkdir(parents=True, exist_ok=True)
    qualifications = [
        {"name": "Jugendflamme 1", "erworben": "03.05.2025", "gueltig_bis": ""},
        {"name": "Erste Hilfe", "erworben": "14.03.2026", "gueltig_bis": "14.03.2028"},
    ]
    members = [
        member(1, "Lena", "Weber", "14.03.2014", portrait(), qualifications, "Danke für deine Hilfe beim Zeltlager."),
        member(2, "Finn", "Berger", "02.08.2013", None, [], "Danke für deinen Einsatz beim Umwelttag."),
    ]
    files = []
    for kind in ("letter", "slides"):
        template = build_sample(kind)
        extension = Path(SAMPLES[kind].filename).suffix
        for name, content in (("template", template), ("result", generate(template, members))):
            path = target / f"{kind}-{name}{extension}"
            path.write_bytes(content)
            files.append(path)
    convert = ["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(target)]
    subprocess.run([*convert, *map(str, files)], check=True, capture_output=True, timeout=180)
    for path in files:
        subprocess.run(
            ["pdftoppm", "-r", "110", "-png", str(path.with_suffix(".pdf")), str(path.with_suffix(""))], check=True
        )
    print("\n".join(sorted(entry.name for entry in target.glob("*.png"))))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
