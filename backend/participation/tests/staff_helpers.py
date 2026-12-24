"""Departments, roles and accounts for the tests of issue #57."""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission

from departments.models import UserDepartmentRole
from members.models import Member
from portal.models import AccountLink

User = get_user_model()


def permission(name):
    app_label, codename = name.split(".")
    return Permission.objects.get(content_type__app_label=app_label, codename=codename)


def make_role(name, *permissions):
    group = Group.objects.create(name=name)
    group.permissions.add(*[permission(p) for p in permissions])
    return group


def make_staff(username, department=None, *roles, **kw):
    user = User.objects.create_user(username, email=f"{username}@example.invalid", password="x", **kw)
    if department is not None:
        UserDepartmentRole.objects.create(user=user, department=department).groups.add(*roles)
    return user


def link_member(user, department, name="Kim"):
    member = Member.objects.create(name=name, lastname="Doppel")
    member.departments.add(department)
    AccountLink.objects.create(user=user, member=member, status="confirmed")
    return member


class StaffWorld:
    """Department "Mitte" with a planner, two carers, one reader and one orders account; "Nord" beside it."""

    @classmethod
    def build(cls, case):
        from departments.models import Department

        case.dept = Department.objects.create(name="Mitte")
        case.other_dept = Department.objects.create(name="Nord", code="nord")
        case.planning = make_role("Planung", "training.can_manage_training", "training.view_trainingsession")
        case.care = make_role(
            "Betreuung",
            "servicebook.change_attendance",
            "servicebook.view_attendance",
            "servicebook.view_service",
            "training.view_trainingsession",
            "training.view_trainingblock",
        )
        case.reading = make_role(
            "Lesen", "servicebook.view_service", "training.view_trainingsession", "training.view_trainingblock"
        )
        case.ordering = make_role("Bestellung", "orders.view_order")
        case.planner = make_staff("planung", case.dept, case.planning)
        case.anna = make_staff("anna", case.dept, case.care)
        case.bert = make_staff("bert", case.dept, case.care)
        case.reader = make_staff("leser", case.dept, case.reading)
        case.buyer = make_staff("einkauf", case.dept, case.ordering)
        case.stranger = make_staff("fremd", case.other_dept, case.care)
