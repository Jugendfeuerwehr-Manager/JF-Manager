"""Word to PDF with LibreOffice: in its own container (``PDF_SERVICE_URL``), otherwise with a local program.

Takes several seconds, so it belongs into the background worker, and in the Compose setup only the worker reaches the
container. Only files that this application built from a checked template go in (``checking.check_operation_template``).
"""

import logging
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 180
CONNECT_SECONDS = 5
SERVICE_PATH = "/forms/libreoffice/convert"  # Gotenberg
FAILED = "Das PDF konnte nicht erstellt werden."
PROGRAMS = ("soffice", "libreoffice")
_PROFILE = """<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry" xmlns:xs="http://www.w3.org/2001/XMLSchema">
<item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="DisableMacrosExecution"
 oor:op="fuse"><value>true</value></prop></item>
<item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="BlockUntrustedRefererLinks"
 oor:op="fuse"><value>true</value></prop></item>
</oor:items>
"""


class PdfUnavailable(Exception):
    """No converter, or it failed; the message is safe to show."""


def _program():
    return next(filter(None, map(shutil.which, PROGRAMS)), None)


def is_available():
    """Whether PDF is set up. A container that is down shows up as a failed conversion, which can be repeated."""
    return bool(settings.PDF_SERVICE_URL) or _program() is not None


def to_pdf(documents):
    """PDF for each Word file, in the same order."""
    if settings.PDF_SERVICE_URL:
        return _convert_in_container(documents)
    return _convert_locally(documents)


def _convert_in_container(documents):
    url = settings.PDF_SERVICE_URL.rstrip("/") + SERVICE_PATH
    results = []
    with requests.Session() as session:
        session.trust_env = False  # personal data: never through a proxy from the environment
        for content in documents:
            try:
                answer = session.post(
                    url,
                    files={"files": ("dokument.docx", content)},
                    timeout=(CONNECT_SECONDS, TIMEOUT_SECONDS),
                    allow_redirects=False,
                )
            except requests.ConnectionError as exc:
                logger.error("PDF service not reachable: %s", type(exc).__name__)
                raise PdfUnavailable("Der PDF-Dienst ist gerade nicht erreichbar. Bitte später noch einmal.") from exc
            except requests.RequestException as exc:
                logger.error("PDF conversion failed: %s", type(exc).__name__)
                raise PdfUnavailable(FAILED) from exc
            if answer.status_code != 200 or not answer.content.startswith(b"%PDF"):
                logger.error("PDF conversion failed with status %s", answer.status_code)
                raise PdfUnavailable(FAILED)
            results.append(answer.content)
    return results


def _convert_locally(documents):
    """One start of LibreOffice serves all files."""
    program = _program()
    if program is None:
        raise PdfUnavailable("Die Umwandlung in PDF ist auf diesem Server nicht eingerichtet.")
    if not documents:
        return []
    with tempfile.TemporaryDirectory(prefix="jf-pdf-") as folder:
        root = Path(folder)
        profile = root / "profile" / "user"
        profile.mkdir(parents=True)
        (profile / "registrymodifications.xcu").write_text(_PROFILE, encoding="utf-8")
        sources = [root / f"{number}.docx" for number in range(len(documents))]
        for source, content in zip(sources, documents, strict=True):
            source.write_bytes(content)
        command = [
            program,
            f"-env:UserInstallation={(root / 'profile').as_uri()}",
            "--headless",
            "--norestore",
            "--convert-to",
            "pdf",
            "--outdir",
            str(root),
            *map(str, sources),
        ]
        # Only what LibreOffice needs: the environment of the worker holds passwords.
        environment = {"PATH": os.environ.get("PATH", ""), "HOME": folder, "TMPDIR": folder, "LANG": "C.UTF-8"}
        try:
            result = subprocess.run(
                command, env=environment, cwd=folder, capture_output=True, timeout=TIMEOUT_SECONDS, check=False
            )
        except (subprocess.TimeoutExpired, OSError) as exc:
            logger.error("PDF conversion failed: %s", type(exc).__name__)
            raise PdfUnavailable(FAILED) from exc
        results = [source.with_suffix(".pdf") for source in sources]
        if not all(path.is_file() and path.read_bytes().startswith(b"%PDF") for path in results):
            logger.error("PDF conversion failed with exit code %s", result.returncode)
            raise PdfUnavailable(FAILED)
        return [path.read_bytes() for path in results]
