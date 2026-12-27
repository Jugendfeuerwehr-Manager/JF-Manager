"""Word to PDF with LibreOffice, if it is installed on the server.

Takes several seconds, so it belongs into the background worker. Only files that this application built from a checked
template go in (``checking.check_operation_template``); macros and links to other servers are switched off as well.
"""

import logging
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 180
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
    return _program() is not None


def to_pdf(documents):
    """PDF for each Word file, in the same order. One start of LibreOffice serves all of them."""
    program = _program()
    if program is None:
        raise PdfUnavailable("Auf dem Server fehlt LibreOffice, deshalb gibt es kein PDF.")
    if not documents:
        return []
    with tempfile.TemporaryDirectory(prefix="jf-pdf-") as folder:
        root = Path(folder)
        settings = root / "profile" / "user"
        settings.mkdir(parents=True)
        (settings / "registrymodifications.xcu").write_text(_PROFILE, encoding="utf-8")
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
            raise PdfUnavailable("Das PDF konnte nicht erstellt werden.") from exc
        results = [source.with_suffix(".pdf") for source in sources]
        if not all(path.is_file() and path.read_bytes().startswith(b"%PDF") for path in results):
            logger.error("PDF conversion failed with exit code %s", result.returncode)
            raise PdfUnavailable("Das PDF konnte nicht erstellt werden.")
        return [path.read_bytes() for path in results]
