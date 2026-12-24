"""End sessions when the identity provider reports a logout."""

import hashlib
import time
from datetime import UTC, datetime

from django.contrib.sessions.models import Session
from django.core.cache import cache

from users.models import CustomUser, UserSession
from users.services import oidc_flow
from users.services.oidc_tokens import LOGOUT_TOKEN_MAX_AGE

# Longer than a token is accepted, so its ``jti`` cannot be used twice.
REPLAY_SECONDS = 2 * LOGOUT_TOKEN_MAX_AGE + 60
# Longer than a login may wait for the local second factor.
ENDED_SECONDS = 900


def _key(kind, *parts):
    return f"oidc_logout_{kind}_{hashlib.sha256(chr(0).join(parts).encode()).hexdigest()}"


def provider_session_ended(issuer, sid) -> bool:
    """True if the provider ended ``sid`` while its login was still waiting here."""
    return bool(sid) and cache.get(_key("ended", issuer, sid)) is not None


def apply_logout(claims) -> int | None:
    """End the sessions named by verified ``claims``; None if the token was used before."""
    issuer = claims["iss"].rstrip("/")
    replay_key = _key("jti", issuer, claims["jti"])
    if not cache.add(replay_key, 1, REPLAY_SECONDS):
        return None
    try:
        return _end_sessions(issuer, claims.get("sid"), claims.get("sub"))
    except Exception:
        # The provider may deliver the same token again.
        cache.delete(replay_key)
        raise


def _end_sessions(issuer, sid, subject):
    devices = UserSession.objects.filter(user__auth_source=CustomUser.AuthSource.OIDC, user__oidc_issuer=issuer)
    if subject:
        devices = devices.filter(user__oidc_subject=subject)
    if sid:
        cache.set(_key("ended", issuer, sid), 1, ENDED_SECONDS)
        devices = devices.filter(oidc_sid=sid[:255])
    ended = 0
    for device in devices.select_related("session"):
        # Filtered again: a confirmation may have bound a new provider session by now.
        current = devices.filter(pk=device.pk)
        deadline = oidc_flow.confirmation_deadline(device.session.get_decoded()) if sid else None
        if deadline is not None and deadline > time.time():
            # authentik replaces its session on every new authentication and reports
            # the old one as ended, just before the confirmation arrives here.
            current.filter(ends_at=None).update(ends_at=datetime.fromtimestamp(deadline, tz=UTC))
            continue
        # Deleting the session row removes the device entry by cascade.
        ended += Session.objects.filter(pk__in=current.values("session_id")).delete()[1].get("sessions.Session", 0)
    return ended
