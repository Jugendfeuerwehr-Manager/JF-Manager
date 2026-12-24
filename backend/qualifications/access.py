"""Who may read or record evidence in which department, and who may see medical records."""

from django.db.models import Q

from departments.models import Department
from departments.role_assignments import scoped_permission
from members.models import Member
from members.selectors import current_members

VIEW = "qualifications.view_qualification"
ADD = "qualifications.add_qualification"
MANAGE_DEMAND = "qualifications.manage_functionrequirement"
HEALTH = "members.view_member_health"


def may(user, permission, department_id):
    return user.is_active and (user.is_superuser or scoped_permission(user, permission, department_id))


def departments_for(user, permission):
    return [d for d in Department.objects.filter(is_active=True).order_by("name") if may(user, permission, d.pk)]


def may_for_member(user, permission, member):
    return user.is_superuser or any(may(user, permission, d.pk) for d in member.departments.all())


def department_members(department_id):
    members = current_members(Member.objects.filter(departments=department_id))
    return members.distinct().order_by("lastname", "name", "pk")


def visible_submissions(user, queryset):
    """Submissions of people whose evidence ``user`` may record; medical ones need the health right too."""
    if user.is_superuser:
        return queryset
    record = [d.pk for d in departments_for(user, ADD)]
    health = [d.pk for d in departments_for(user, HEALTH)]
    allowed = Q(member__departments__in=record) & (Q(type__is_medical=False) | Q(member__departments__in=health))
    return queryset.filter(allowed).distinct()
