"""Keep personal data out of application logs (DSGVO data minimisation)."""

import logging
import re


def mask_email(address):
    """``eva.muster@example.org`` -> ``e***@example.org``; enough to tell recipients apart."""
    if not address or "@" not in str(address):
        return "***"
    local, _, domain = str(address).partition("@")
    return f"{local[:1]}***@{domain}"


# Paths that carry a secret; nginx masks the same ones in its access log (frontend/nginx.conf).
SECRET_PATHS = re.compile(r"(/api/v1/calendar/|/api/v1/attachment-preview/\d+/|/reset-password/|/a/)[^\s\"'?]+")


class RedactSecretPaths(logging.Filter):
    """Django logs the path of failed requests; secrets in it must not reach the log."""

    def filter(self, record):
        message = record.getMessage()
        redacted = SECRET_PATHS.sub(r"\1[redacted]", message)
        if redacted != message:
            record.msg, record.args = redacted, ()
        return True
