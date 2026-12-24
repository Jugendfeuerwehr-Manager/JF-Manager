"""Which staff accounts are asked for a service (issue #57, E20).

The audience of a service is the union of its chosen circles and people, or the default circle of
its department. Only active staff accounts with a role in the department belong to it, so leaving
the department ends it everywhere. ``audience_ids`` answers "who?" for one service and ``audience_q``
"which services?" for one account; both follow the same rules (see ``tests/test_staff_audience.py``).

A person counts once per service: a staff account whose linked member record already takes part as a
participant is not asked as staff, and a member whose account is asked as staff is not asked as a
participant.
"""

from django.contrib.auth import get_user_model
from django.db.models import Exists, OuterRef, Q
from rest_framework.exceptions import ValidationError

from servicebook.linked_people import members_for_staff, staff_for_members
from training.models import TrainingSession

from .changes import ACTIVE
from .models import Registration, SessionParticipation, StaffCircle
from .service import effective_defaults, participation_for

User = get_user_model()
# Staff who record attendance look after the service; inventory or order roles do not count.
STAFF_RIGHT = "servicebook.change_attendance"
MAX_REMINDERS = 6
MAX_REMINDER_HOURS = 14 * 24


# ----------------------------------------------------------------------------- one service -> accounts
def department_staff(department_id):
    """Active staff accounts with a role in the department."""
    return User.objects.filter(
        is_active=True, account_kind=User.AccountKind.STAFF, department_roles__department_id=department_id
    ).distinct()


def _right(prefix=""):
    app_label, codename = STAFF_RIGHT.split(".")
    return Q(
        **{
            f"{prefix}groups__permissions__content_type__app_label": app_label,
            f"{prefix}groups__permissions__codename": codename,
        }
    )


def _direct_right():
    app_label, codename = STAFF_RIGHT.split(".")
    return Q(user_permissions__content_type__app_label=app_label, user_permissions__codename=codename)


def _built_in_ids(department_id):
    by_role = Q(department_roles__department_id=department_id) & _right("department_roles__")
    pool = department_staff(department_id)
    in_role = pool.filter(pk__in=User.objects.filter(by_role).values("pk")).values_list("pk", flat=True)
    globally = pool.filter(pk__in=User.objects.filter(_right() | _direct_right()).values("pk"))
    return set(in_role) | set(globally.values_list("pk", flat=True))


def circle_user_ids(circle):
    in_role = User.objects.filter(
        department_roles__department_id=circle.department_id, department_roles__groups__in=circle.roles.all()
    )
    chosen = Q(pk__in=circle.users.values("pk")) | Q(pk__in=in_role.values("pk"))
    return set(department_staff(circle.department_id).filter(chosen).values_list("pk", flat=True))


def _filled_default_circles():
    """Default circles with content; an empty one falls back to the built-in circle."""
    return (
        StaffCircle.objects.filter(is_default=True, archived_at__isnull=True)
        .filter(
            Exists(StaffCircle.users.through.objects.filter(staffcircle_id=OuterRef("pk")))
            | Exists(StaffCircle.roles.through.objects.filter(staffcircle_id=OuterRef("pk")))
        )
        .order_by()
    )


def default_user_ids(department_id):
    if department_id is None:
        return set()
    circle = _filled_default_circles().filter(department_id=department_id).first()
    return circle_user_ids(circle) if circle else _built_in_ids(department_id)


def selection_ids(department_id, circles, users):
    """Accounts reached by a selection that may not be saved yet."""
    circles, user_ids = list(circles), {user.pk for user in users}
    if not circles and not user_ids:
        return default_user_ids(department_id)
    ids = set()
    for circle in circles:
        ids |= circle_user_ids(circle)
    if user_ids:
        ids |= set(department_staff(department_id).filter(pk__in=user_ids).values_list("pk", flat=True))
    return ids


def audience_ids(session, participation=None):
    """Everybody selected for the service, whether or not an answer is wanted."""
    participation = participation or participation_for(session)[0]
    if participation.pk is None:
        return default_user_ids(session.department_id)
    return selection_ids(session.department_id, participation.staff_circles.all(), participation.staff_users.all())


def wants_staff_answers(participation, defaults):
    if participation.staff_request is None:
        return defaults["staff_request"]
    return participation.staff_request


def taking_part_as_member(session, user_ids):
    """Accounts whose linked member record holds an active registration."""
    links = members_for_staff(user_ids)
    if not links:
        return set()
    active = set(
        Registration.objects.filter(session=session, member_id__in=links.values(), state__in=ACTIVE).values_list(
            "member_id", flat=True
        )
    )
    return {user_id for user_id, member_id in links.items() if member_id in active}


def asked_ids(session, participation=None, defaults=None):
    """Accounts asked for an answer as staff; empty when the service does not ask its staff."""
    participation = participation or participation_for(session)[0]
    defaults = defaults or effective_defaults(session.department_id)
    if not wants_staff_answers(participation, defaults):
        return set()
    ids = audience_ids(session, participation)
    return ids - taking_part_as_member(session, ids)


def members_asked_as_staff(session, member_ids, participation=None):
    """The part of ``member_ids`` whose own account is asked as staff for this service."""
    links = staff_for_members(member_ids)
    if not links:
        return set()
    asked = asked_ids(session, participation)
    return {member_id for member_id, user_id in links.items() if user_id in asked}


# ----------------------------------------------------------------------------- one account -> services
def _circles_of(user):
    ids = set()
    for role in user.department_roles.prefetch_related("groups"):
        groups = [group.pk for group in role.groups.all()]
        circles = StaffCircle.objects.filter(department_id=role.department_id)
        ids |= set(circles.filter(Q(users=user) | Q(roles__in=groups)).values_list("pk", flat=True))
    return ids


def audience_q(user):
    """Condition on ``TrainingSession`` for the services ``user`` is selected for."""
    nothing = Q(pk__in=[])
    if not user.is_active or user.is_portal_account:
        return nothing
    departments = set(user.department_roles.values_list("department_id", flat=True))
    if not departments:
        return nothing
    circles = _circles_of(user)
    filled = dict(_filled_default_circles().filter(department_id__in=departments).values_list("department_id", "pk"))
    built_in = departments - set(filled)
    if built_in and not User.objects.filter(pk=user.pk).filter(_right() | _direct_right()).exists():
        built_in &= set(user.department_roles.filter(_right()).values_list("department_id", flat=True))
    by_default = built_in | {department for department, circle in filled.items() if circle in circles}

    rows = SessionParticipation.objects.filter(session=OuterRef("pk"))
    chosen = Exists(rows.filter(staff_circles__isnull=False)) | Exists(rows.filter(staff_users__isnull=False))
    return (
        Q(Exists(rows.filter(staff_circles__in=circles)))
        | Q(Exists(rows.filter(staff_users=user)), department_id__in=departments)
        | (Q(department_id__in=by_default) & ~Q(chosen))
    )


def sessions_for_staff(user):
    return TrainingSession.objects.filter(audience_q(user))


# ----------------------------------------------------------------------------- writing
def set_restricted(session, restricted):
    """Hide or show a service together with its service book entry."""
    from servicebook.models import Service

    if session.restricted != restricted:
        session.restricted = restricted
        session.save(update_fields=["restricted", "updated_at"])
    Service.objects.filter(training_session=session).exclude(restricted=restricted).update(restricted=restricted)


def clean_selection(department_id, circle_ids, user_ids):
    """``(circles, users)`` for the ids, or a field error for anything that does not belong to the department."""
    circle_ids, user_ids = set(circle_ids), set(user_ids)
    circles = list(StaffCircle.objects.filter(pk__in=circle_ids, department_id=department_id, archived_at__isnull=True))
    if len(circles) != len(circle_ids):
        raise ValidationError({"staff_circles": "Ein Personenkreis gehört nicht zur Abteilung oder ist archiviert."})
    users = list(department_staff(department_id).filter(pk__in=user_ids))
    if len(users) != len(user_ids):
        raise ValidationError({"staff_users": "Eine Person hat keine Rolle in dieser Abteilung."})
    return circles, users


def configure_new_session(session, *, circle_ids=(), user_ids=(), staff_request=None):
    """Store who is asked together with a new service, before its publication is announced."""
    if not circle_ids and not user_ids and staff_request is None:
        return
    circles, users = clean_selection(session.department_id, circle_ids, user_ids)
    participation, persisted = participation_for(session)
    if not persisted:
        participation.revision = 1
    if staff_request is not None:
        participation.staff_request = staff_request
    participation.save()
    set_selection(participation, circles=circles, users=users)


def set_selection(participation, *, circles=None, users=None):
    if circles is not None:
        participation.staff_circles.set(circles)
    if users is not None:
        participation.staff_users.set(users)


def staff_snapshot(session, participation):
    """What an exercise template keeps; an explicit deadline belongs to one date and is left out."""
    return {
        "restricted": session.restricted,
        "staff_request": participation.staff_request,
        "circles": sorted(participation.staff_circles.values_list("pk", flat=True)),
        "users": sorted(participation.staff_users.values_list("pk", flat=True)),
        "reminders": participation.reminders,
    }


def apply_staff_snapshot(session, participation, staff):
    if not staff:
        return
    participation.staff_request = staff.get("staff_request")
    participation.reminders = staff.get("reminders")
    participation.save(update_fields=["staff_request", "reminders", "updated_at"])
    set_selection(
        participation,
        circles=StaffCircle.objects.filter(
            pk__in=staff.get("circles", []), department_id=session.department_id, archived_at__isnull=True
        ),
        users=department_staff(session.department_id).filter(pk__in=staff.get("users", [])),
    )
    set_restricted(session, bool(staff.get("restricted")))
