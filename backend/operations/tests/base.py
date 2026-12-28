from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from departments.models import Department, UserDepartmentRole
from equipment.models import Asset, EquipmentGroup
from members.models import Member
from operations.models import Operation, OperationVehicle

User = get_user_model()
URL = "/api/v1/operations/"
LEADERSHIP = ("view_operation", "add_operation", "change_operation", "finalize_operation", "write_vehicle_report")


class OperationTestCase(TestCase):
    """Zwei Einsatzabteilungen und eine Jugendabteilung; Konten haben nur Abteilungsrollen."""

    def setUp(self):
        self.mitte = Department.objects.create(name="Mitte", code="mitte", kind="einsatz")
        self.nord = Department.objects.create(name="Nord", code="nord", kind="einsatz")
        self.youth = Department.objects.create(name="Jugend", code="jugend", kind="jugend")
        self.anna, self.ben = self.member("Anna", self.mitte), self.member("Ben", self.mitte)
        self.nele, self.kid = self.member("Nele", self.nord), self.member("Kim", self.youth)
        self.hlf = self.asset("FZG", "HLF 20", self.mitte)
        self.pa = self.asset("GAS", "PA 1", self.mitte, vehicle=self.hlf)
        self.mask = self.asset("GAS", "Maske 1", self.mitte)
        self.saw = self.asset("GSO", "Motorsäge", self.mitte, vehicle=self.hlf)
        self.foreign_saw = self.asset("GSO", "Fremde Säge", self.nord)
        self.operation = Operation.objects.create(
            department=self.mitte, keyword="B 3 Zimmerbrand", street="Lindenstraße 14", alarm_at=timezone.now()
        )
        self.line = OperationVehicle.objects.create(operation=self.operation, vehicle=self.hlf)
        self.url = f"{URL}{self.operation.pk}/"

    def member(self, name, department):
        member = Member.objects.create(name=name, lastname="Test")
        member.departments.add(department)
        return member

    def asset(self, group, name, department, **extra):
        return Asset.objects.create(
            group=EquipmentGroup.objects.get(code=group), name=name, department=department, **extra
        )

    def client_for(self, username, *permissions, department=None):
        """Konto mit den Rechten (``app.name`` oder Name aus operations) nur in einer Abteilung."""
        user = User.objects.create_user(username, f"{username}@example.org", "x", first_name=username.title())
        if permissions:
            group = Group.objects.create(name=f"g-{username}")
            for name in permissions:
                app, _, code = name.rpartition(".")
                group.permissions.add(
                    Permission.objects.get(content_type__app_label=app or "operations", codename=code)
                )
            role = UserDepartmentRole.objects.create(user=user, department=department or self.mitte)
            role.groups.add(group)
        client = APIClient(SERVER_NAME="localhost")
        client.force_authenticate(user)
        client.account = user
        return client

    def leadership(self):
        return self.client_for("leitung", *LEADERSHIP)
