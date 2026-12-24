"""Hidden services: only selected people and planners know that they exist (issue #57, E21).

Every query that returns exercises, their blocks, service book entries or attendance to a user goes
through ``visible_sessions`` or ``visible_services``. A hidden service answers 404, never 403, so its
existence is not revealed. These filters only take away: the usual rights still apply on top.

A hidden service is seen by: planners of its department, its creator, its lead, everybody selected
for it, and everybody who has already answered or was recorded there. The service book entry keeps
its own ``restricted`` flag, so it stays hidden after the exercise was deleted.
"""

from django.db.models import Q

from training.models import TrainingSession

PLANNING = "training.can_manage_training"


def _planned_by(user, field):
    from portal.invitations import departments_with_permission

    departments = departments_with_permission(user, PLANNING)
    if departments is None:
        return Q()
    return Q(**{f"{field}__in": departments})


def _hidden_sessions_for(user):
    from participation.audience import audience_q

    hidden = TrainingSession.objects.filter(restricted=True).order_by()
    if not user or not user.is_authenticated or user.is_portal_account:
        return hidden.none()
    planned = _planned_by(user, "department_id")
    if not planned:
        return hidden
    own = hidden.filter(
        Q(created_by=user) | Q(staff_responses__user=user) | Q(servicebook_entry__operations_manager=user)
    )
    return hidden.filter(planned | audience_q(user) | Q(pk__in=own.values("pk")))


def visible_sessions(user, queryset, prefix=""):
    """``queryset`` without hidden sessions of others; ``prefix`` is the path to the session (``session__``)."""
    shown = Q(**{f"{prefix}restricted": False})
    if TrainingSession.objects.filter(restricted=True).exists():
        shown |= Q(**{f"{prefix}pk__in": _hidden_sessions_for(user).values("pk")})
    return queryset.filter(shown)


def _hidden_services_for(user):
    from servicebook.models import Service

    hidden = Service.objects.filter(restricted=True).order_by()
    if not user or not user.is_authenticated or user.is_portal_account:
        return hidden.none()
    planned = _planned_by(user, "department_id")
    if not planned:
        return hidden
    own = hidden.filter(
        Q(operations_manager=user)
        | Q(staff_attendances__person=user)
        | Q(training_session__in=_hidden_sessions_for(user).values("pk"))
    )
    return hidden.filter(planned | Q(pk__in=own.values("pk")))


def visible_services(user, queryset, prefix=""):
    """Same for service book entries; ``prefix`` is the path to the entry (``service__``)."""
    from servicebook.models import Service

    shown = Q(**{f"{prefix}restricted": False})
    if prefix:
        shown |= Q(**{f"{prefix}isnull": True})
    if Service.objects.filter(restricted=True).exists():
        shown |= Q(**{f"{prefix}pk__in": _hidden_services_for(user).values("pk")})
    return queryset.filter(shown)


def can_see(user, session):
    if not session.restricted:
        return True
    return _hidden_sessions_for(user).filter(pk=session.pk).exists()


def can_see_service(user, service):
    if not service.restricted:
        return True
    return _hidden_services_for(user).filter(pk=service.pk).exists()
