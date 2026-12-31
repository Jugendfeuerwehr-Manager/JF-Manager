"""Calendar subscription (CAL-01, issue #57): the own services of one account as an iCalendar file.

Calendar apps cannot sign in, so the address itself is the secret. This is an exception to "sessions
only" (AGENTS.md, rule 2) and it is kept narrow. ``department_calendar`` reuses the address handling
for the services of a department.

* The address holds 256 random bits. Only its hash is stored, so neither the database nor a backup
  reveals a working address.
* It opens this one file, read-only. It is no login: nothing here creates or uses a session, and no
  other endpoint accepts it.
* Rights are evaluated on every request like in the app: a deactivated account, a revoked address
  or the organisation switch ends it at once, a lost role empties it.
* The file leaves the installation (often to Google or Apple). It names no person and no reason,
  and hidden services appear without title and place.
* Whoever finds an old address gains nothing: addresses that were not used for ``UNUSED_DAYS`` expire.
"""

import hashlib
import logging
import re
import secrets
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from training.models import TrainingSession

from .duties import SHOWN, duties_for
from .models import CalendarSubscription
from .service import ParticipationError, target_sessions_for

security_log = logging.getLogger("security.calendar")
TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}")
MAX_PER_ACCOUNT = 10
UNUSED_DAYS = 180
PAST_DAYS, FUTURE_DAYS = 30, 365
MAX_EVENTS = 500
USED_WRITE_INTERVAL = timedelta(minutes=10)
HIDDEN_TITLE = "Dienst für ausgewählte Personen"
MARKS = {"yes": "(+)", "no": "(-)", "open": "(?)"}
LABELS = {"yes": "Zugesagt", "no": "Abgesagt", "open": "Rückmeldung offen"}
# States of a member as participant; "not_selected" is left out of the calendar.
MEMBER_STATES = {
    "registered": "yes",
    "assigned": "yes",
    "expected": "yes",
    "cancelled": "no",
    "waitlisted": "open",
    "applied": "open",
    "no_response": "open",
}


# ----------------------------------------------------------------------------- addresses
def feed_enabled():
    from dynamic_preferences.registries import global_preferences_registry

    return bool(global_preferences_registry.manager()["service__calendar_feed"])


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def _in_use(now=None):
    since = (now or timezone.now()) - timedelta(days=UNUSED_DAYS)
    return Q(last_used_at__gte=since) | Q(last_used_at__isnull=True, created_at__gte=since)


def usable(now=None, model=CalendarSubscription):
    """Addresses that have not expired from lack of use."""
    return model.objects.filter(_in_use(now))


def expired(now=None, model=CalendarSubscription):
    """The opposite; the daily clean-up deletes them."""
    return model.objects.exclude(pk__in=usable(now, model).values("pk"))


def new_token():
    """``(token, hash)``; only the hash may be stored."""
    token = secrets.token_urlsafe(32)
    return token, _hash(token)


def with_token(token, model):
    """Usable addresses for ``token``: one row, or none for anything that must not be answered."""
    if not TOKEN_PATTERN.fullmatch(token) or not feed_enabled():
        return model.objects.none()
    return usable(model=model).filter(token_hash=_hash(token))


def require_enabled():
    if not feed_enabled():
        raise ParticipationError("calendar_off", "Kalender-Abos sind in dieser Organisation nicht freigeschaltet.")


def create_subscription(user, name):
    """``(subscription, token)``; the token is not stored and cannot be shown again."""
    require_enabled()
    token, token_hash = new_token()
    with transaction.atomic():
        get_user_model().objects.select_for_update().get(pk=user.pk)  # serialises the limit
        CalendarSubscription.objects.filter(user=user).exclude(pk__in=usable().values("pk")).delete()
        if CalendarSubscription.objects.filter(user=user).count() >= MAX_PER_ACCOUNT:
            raise ParticipationError(
                "limit", f"Mehr als {MAX_PER_ACCOUNT} Kalender-Abos sind nicht möglich. Bitte widerrufe ein altes."
            )
        subscription = CalendarSubscription.objects.create(user=user, name=name, token_hash=token_hash)
    security_log.info("calendar subscription created user=%s subscription=%s", user.pk, subscription.pk)
    return subscription, token


def revoke_subscription(user, subscription_id):
    """Only own subscriptions; returns whether there was one."""
    deleted, _ = CalendarSubscription.objects.filter(user=user, pk=subscription_id).delete()
    if deleted:
        security_log.info("calendar subscription revoked user=%s subscription=%s", user.pk, subscription_id)
    return bool(deleted)


def revoke_all(user_id, reason):
    deleted, _ = CalendarSubscription.objects.filter(user_id=user_id).delete()
    if deleted:
        security_log.info("calendar subscriptions revoked user=%s count=%s reason=%s", user_id, deleted, reason)


def subscription_for(token):
    """The subscription behind ``token``, or None for anything that must not be answered."""
    User = get_user_model()
    return (
        with_token(token, CalendarSubscription)
        .select_related("user")
        .filter(user__is_active=True, user__account_kind=User.AccountKind.STAFF)
        .first()
    )


def mark_used(subscription, now=None):
    now = now or timezone.now()
    last = subscription.last_used_at
    if last is None or now - last >= USED_WRITE_INTERVAL:
        type(subscription).objects.filter(pk=subscription.pk).update(last_used_at=now)


# ----------------------------------------------------------------------------- content
def window(now=None):
    """Services shared with calendars at all: no drafts, a limited period."""
    today = timezone.localdate(now or timezone.now())
    return TrainingSession.objects.filter(
        status__in=SHOWN,
        date__gte=today - timedelta(days=PAST_DAYS),
        date__lte=today + timedelta(days=FUTURE_DAYS),
    )


def line(text):
    """One line without control characters; the library escapes the rest."""
    return re.sub(r"[\x00-\x1f\x7f\u2028\u2029]+", " ", text or "").strip()


def _member_entries(user, sessions):
    """``[(session, state)]`` as a participant, like the list under "Mein Bereich"."""
    from portal.people import portal_self

    from .portal_views import build_items

    member = portal_self(user)
    if member is None:
        return []
    rows = list(target_sessions_for(member).filter(pk__in=sessions.values("pk")).distinct()[:MAX_EVENTS])
    by_id = {session.pk: session for session in rows}
    entries = []
    for item in build_items(member, rows):
        state = MEMBER_STATES.get(item["state"])
        # Neither registered nor able to register any more: not a service of this person.
        if state is None or (item["state"] == "no_response" and not item["may_register"]):
            continue
        if item["state"] == "expected" and not item["eligibility"]["ok"]:
            continue
        entries.append((by_id[item["id"]], state))
    return entries


def entries_for(user, now=None):
    """``[(session, state, route)]`` of the account as staff and as linked member, each service once."""
    sessions = window(now)
    entries = {
        duty.session.pk: (duty.session, duty.state, f"/ich/dienste/{duty.session.pk}")
        for duty in duties_for(user, sessions)
    }
    for session, state in _member_entries(user, sessions):
        entries.setdefault(session.pk, (session, state, "/ich/dienste"))
    return sorted(entries.values(), key=lambda e: (e[0].date, e[0].start_time, e[0].pk))[:MAX_EVENTS]


def _utc(day, clock):
    return timezone.make_aware(datetime.combine(day, clock)).astimezone(UTC)


def base_event(session, host):
    """Identity and time of a service; what else a calendar may know is up to the caller."""
    from icalendar import Event

    start, end = _utc(session.date, session.start_time), _utc(session.date, session.end_time)
    event = Event()
    event.add("uid", f"dienst-{session.pk}@{host}")
    event.add("dtstamp", session.updated_at.astimezone(UTC))
    event.add("sequence", session.revision)
    event.add("dtstart", start)
    event.add("dtend", end if end > start else end + timedelta(days=1))
    return event


def _event(session, state, link, host):
    cancelled = session.status == TrainingSession.Status.CANCELLED
    title = HIDDEN_TITLE if session.restricted else line(session.title)
    event = base_event(session, host)
    event.add("summary", f"Abgesagt: {title}" if cancelled else f"{MARKS[state]} {title}")
    event.add("status", "CANCELLED" if cancelled else ("TENTATIVE" if state == "open" else "CONFIRMED"))
    # A declined or cancelled service does not block the time.
    event.add("transp", "TRANSPARENT" if cancelled or state == "no" else "OPAQUE")
    # No CLASS: with "PRIVATE", Google shows subscribers only "busy" instead of the title (#95).
    if session.location and not session.restricted:
        event.add("location", line(session.location))
    text = "Der Dienst fällt aus." if cancelled else f"Deine Rückmeldung: {LABELS[state]}"
    event.add("description", f"{text}\nAnsehen und ändern: {link}")
    event.add("url", link)
    return event


def calendar_host():
    return urlsplit(settings.FRONTEND_URL).hostname or "jf-manager"


def new_calendar(product, name):
    from icalendar import Calendar

    calendar = Calendar()
    calendar.add("prodid", f"-//JF-Manager//{product}//DE")
    calendar.add("version", "2.0")
    calendar.add("calscale", "GREGORIAN")
    calendar.add("method", "PUBLISH")
    calendar.add("x-wr-calname", name)
    calendar.add("x-published-ttl", "PT1H")
    return calendar


def render_calendar(user, now=None):
    """The iCalendar file as bytes."""
    base_url = settings.FRONTEND_URL.rstrip("/")
    host = calendar_host()
    calendar = new_calendar("Meine Dienste", "Meine Dienste")
    for session, state, route in entries_for(user, now):
        calendar.add_component(_event(session, state, f"{base_url}{route}", host))
    return calendar.to_ical()
