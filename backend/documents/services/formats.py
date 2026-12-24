"""The file formats a template may have; the result has the same format as its template."""

import io
import zipfile
from dataclasses import dataclass
from pathlib import Path

OPENXML = "application/vnd.openxmlformats-officedocument."


@dataclass(frozen=True)
class FileFormat:
    extension: str
    label: str
    content_type: str
    main_part: str


DOCX = FileFormat(".docx", "Word-Datei", f"{OPENXML}wordprocessingml.document", "word/document.xml")
PPTX = FileFormat(".pptx", "PowerPoint-Datei", f"{OPENXML}presentationml.presentation", "ppt/presentation.xml")
FORMATS = {entry.extension: entry for entry in (DOCX, PPTX)}


def format_of_name(filename):
    return FORMATS.get(Path(filename).suffix.lower())


def format_of_content(content):
    """The format by the parts inside, or ``None``."""
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            names = set(archive.namelist())
    except (zipfile.BadZipFile, OSError):
        return None
    return next((entry for entry in FORMATS.values() if entry.main_part in names), None)
