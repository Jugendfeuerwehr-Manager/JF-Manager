"""Deployment checks for state that must be shared between server processes."""

from django.conf import settings
from django.core.checks import Error, Tags, register
from django.db import DatabaseError, connection

PROCESS_LOCAL_CACHES = {
    "django.core.cache.backends.locmem.LocMemCache",
    "django.core.cache.backends.dummy.DummyCache",
}


@register(Tags.security, deploy=True)
def shared_cache_check(app_configs, **kwargs):
    """Login/MFA rate limits and OIDC one-time state live in the default cache.

    A per-process cache multiplies every limit by the number of workers and lets
    an OIDC state be redeemed once per process.
    """
    backend = settings.CACHES.get("default", {}).get("BACKEND", "")
    if backend in PROCESS_LOCAL_CACHES:
        return [
            Error(
                "Der Standard-Cache ist prozesslokal; Anmeldelimits und OIDC-Einmalmarken wären nicht wirksam.",
                hint="REDIS_URL auf einen gemeinsamen Redis setzen (siehe docs/operations/production-security.md).",
                id="users.E001",
            )
        ]
    return []


@register(Tags.compatibility, deploy=True)
def database_encoding_check(app_configs, **kwargs):
    """PostgreSQL must store text as UTF-8 (issue #49).

    A SQL_ASCII database refuses every escaped umlaut in jsonb ("Straße" in a
    form label) and cannot compare or search umlauts case-insensitively.
    """
    if connection.vendor != "postgresql":
        return []
    try:
        with connection.cursor() as cursor:
            cursor.execute("SHOW server_encoding")
            encoding = cursor.fetchone()[0]
    except DatabaseError:
        return []  # An unreachable database is reported elsewhere.
    if encoding.upper() == "UTF8":
        return []
    return [
        Error(
            f"Die Datenbank verwendet den Zeichensatz {encoding} statt UTF8; Umlaute in Formularen lassen sich "
            "nicht speichern.",
            hint="Umstellen mit: sudo jfctl doctor (siehe docs/operations/ops-jfctl.md).",
            id="users.E002",
        )
    ]
