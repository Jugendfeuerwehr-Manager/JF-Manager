"""An entry became visible to parents (issue #58): inbox, e-mail and push for the portal accounts.

Recipients are the portal accounts acting for the member: parents who still see
the child and the member's own account. Title, mail and push name the person
and the day, never the text: that stays behind the portal sign-in. The kind
``parent_note`` can be switched off per account for e-mail and push.
"""

from .actions import make_link
from .dispatch import common_context, queue_email, queue_push
from .inbox import notify
from .models import InboxItem
from .producers import WEEKDAYS, accounts_for_member

KIND = "parent_note"


def _day(value):
    return f"{WEEKDAYS[value.weekday()]} {value:%d.%m.%Y}"


def parent_note_published(event_id):
    from members.models import Event

    event = Event.objects.select_related("member", "service", "type").filter(pk=event_id).first()
    if event is None or event.member is None or not event.parent_visible:
        return []
    member = event.member
    service = event.service
    day = service.start.date() if service is not None else event.datetime
    topic = (service.topic if service is not None else "") or (event.type.name if event.type else "")
    route = f"/portal/rueckmeldungen?person={member.pk}"
    items = []
    for user, relation in accounts_for_member(member):
        title = f"Neue Rückmeldung zu {member.name}" if relation == "child" else "Neue Rückmeldung für dich"
        item = notify(
            kind=KIND,
            category=InboxItem.Category.PARTICIPATION,
            title=title,
            recipients=[user],
            link=route,
            obj=event,
        )
        open_url = make_link(user, "open", {"r": route})
        context = {
            **common_context(
                user, open_url=open_url, actions=[{"label": "Rückmeldung öffnen", "url": open_url, "style": "primary"}]
            ),
            "person": {"first_name": member.name if relation == "child" else "dich"},
            "note": {"date": _day(day), "topic": topic, "with_service": service is not None},
        }
        queue_email(KIND, user, context, event_key=f"{KIND}:{event.pk}:{user.pk}")
        queue_push(user, item, "participation")
        items.append(item)
    return items
