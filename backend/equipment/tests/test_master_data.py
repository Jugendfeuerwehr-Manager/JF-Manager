"""Phase H: Stücke anlegen (auch „wie Stück X“), pflegen, verladen, aussondern - Rechte je Gerätegruppe und Outbox."""

from datetime import date

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.test import TestCase
from rest_framework.test import APIClient

from departments.models import Department, UserDepartmentRole
from equipment.models import Asset, EquipmentGroup, GroupAccess
from external_sync.models import SyncBinding, SyncJob, SyncOutboxEvent
from external_sync.mp_feuer.apply import _bind
from members.models import Member

User = get_user_model()
URL = "/api/v1/equipment/assets/"


class MasterDataTests(TestCase):
    def setUp(self):
        self.department = Department.objects.create(name="Einsatz", code="einsatz")
        self.gso = EquipmentGroup.objects.get(code="GSO")
        self.kld = EquipmentGroup.objects.get(code="KLD")
        self.fzg = EquipmentGroup.objects.get(code="FZG")
        self.template = Asset.objects.create(
            group=self.gso,
            department=self.department,
            number="H-1",
            name="Hohlstrahlrohr",
            model="C 52",
            manufacturer="AWG",
            barcode="111",
            serial_number="S1",
            location="Gerätehaus",
            max_washes=None,
        )
        self.vehicle = Asset.objects.create(group=self.fzg, department=self.department, name="HLF20", plate="HD-FL 461")
        # Gerätewart: darf Geräte (GSO) verwalten, Kleidung nur ansehen
        self.user = User.objects.create_user("gw", password="x")
        role = Group.objects.create(name="gw")
        role.permissions.set(
            Permission.objects.filter(
                content_type__app_label="equipment", codename__in=["view_asset", "change_asset", "add_asset"]
            )
        )
        GroupAccess.objects.create(role=role, group=self.gso, level=GroupAccess.Level.MANAGE)
        GroupAccess.objects.create(role=role, group=self.kld, level=GroupAccess.Level.VIEW)
        UserDepartmentRole.objects.create(user=self.user, department=self.department).groups.add(role)
        self.client = APIClient(SERVER_NAME="localhost")
        self.client.force_authenticate(self.user)

    def test_create_new_asset(self):
        response = self.client.post(
            URL, {"group": "GSO", "department": self.department.pk, "name": "Kübelspritze"}, format="json"
        )
        self.assertEqual(response.status_code, 201, response.content)
        asset = Asset.objects.get(pk=response.json()["id"])
        self.assertEqual(asset.status, Asset.Status.READY)
        self.assertEqual(asset.group, self.gso)

    def test_copy_takes_descriptive_data_but_not_identifiers(self):
        response = self.client.post(URL, {"copy_from": self.template.pk, "number": "H-2"}, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        copy = Asset.objects.get(pk=response.json()["id"])
        self.assertEqual(
            (copy.name, copy.model, copy.manufacturer, copy.location, copy.group, copy.department),
            ("Hohlstrahlrohr", "C 52", "AWG", "Gerätehaus", self.gso, self.department),
        )
        self.assertEqual((copy.number, copy.barcode, copy.serial_number), ("H-2", "", ""))
        self.assertEqual(copy.copied_from, self.template)

    def test_create_needs_manage_level_for_the_group(self):
        response = self.client.post(
            URL, {"group": "KLD", "department": self.department.pk, "name": "Jacke"}, format="json"
        )
        self.assertEqual(response.status_code, 403)
        missing = self.client.post(URL, {"department": self.department.pk, "name": "x"}, format="json")
        self.assertEqual(missing.status_code, 400)
        self.assertIn("group", missing.json())

    def test_status_retired_only_via_retire(self):
        response = self.client.patch(f"{URL}{self.template.pk}/", {"status": "retired"}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_retire_and_reactivate(self):
        member = Member.objects.create(name="Max", lastname="M")
        self.template.member = member
        self.template.save()
        response = self.client.post(
            f"{URL}{self.template.pk}/retire/", {"date": "2026-12-01", "reason": "Defekt"}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.template.refresh_from_db()
        self.assertEqual(
            (self.template.status, self.template.retired_at, self.template.retired_reason, self.template.member),
            ("retired", date(2026, 12, 1), "Defekt", None),
        )
        self.assertEqual(self.client.post(f"{URL}{self.template.pk}/reactivate/").status_code, 200)
        self.template.refresh_from_db()
        self.assertEqual(
            (self.template.status, self.template.retired_at, self.template.retired_reason), ("ready", None, "")
        )
        self.assertEqual(self.client.post(f"{URL}{self.template.pk}/reactivate/").status_code, 400)

    def test_load_on_vehicle_ends_handout(self):
        self.template.member = Member.objects.create(name="Max", lastname="M")
        self.template.save()
        response = self.client.patch(
            f"{URL}{self.template.pk}/", {"vehicle": self.vehicle.pk, "compartment": "G3"}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.template.refresh_from_db()
        self.assertEqual(
            (self.template.vehicle, self.template.compartment, self.template.member), (self.vehicle, "G3", None)
        )
        self.client.patch(f"{URL}{self.template.pk}/", {"vehicle": None}, format="json")
        self.template.refresh_from_db()
        self.assertEqual((self.template.vehicle, self.template.compartment), (None, ""))

    def test_due_list_ignores_active_department_hint(self):
        # Das Frontend hängt bei jedem GET die aktive Abteilung an; Geräte der Einsatzabteilung bleiben trotzdem sichtbar.
        from equipment.models import AssetInspection
        from equipment.services import recompute

        youth = Department.objects.create(name="Jugend", code="jf")
        AssetInspection.objects.create(
            asset=self.template, code="SICHT", title="Sicht", date=date(2026, 12, 1), result="planned"
        )
        recompute([self.template.pk])
        admin = User.objects.create_superuser("root", "r@example.org", "x")
        self.client.force_authenticate(admin)
        response = self.client.get("/api/v1/equipment/due/", {"department": youth.pk})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"], 1)
        explicit = self.client.get("/api/v1/equipment/due/", {"asset_department": youth.pk})
        self.assertEqual(explicit.json()["count"], 0)

    def test_only_vehicles_can_be_locations(self):
        other = Asset.objects.create(group=self.gso, department=self.department, name="Kiste")
        response = self.client.patch(f"{URL}{self.template.pk}/", {"vehicle": other.pk}, format="json")
        self.assertEqual(response.status_code, 400)


class MasterDataOutboxTests(TestCase):
    def setUp(self):
        self.job = SyncJob.objects.create(name="MPF", provider=SyncJob.Provider.MP_FEUER)
        self.department = Department.objects.create(name="Einsatz", code="einsatz")
        self.local = Department.objects.create(name="Nur JFM", code="lokal")
        _bind(self.job, SyncBinding.ObjectType.DEPARTMENT, "PER:ABT-1", self.department)
        self.gso = EquipmentGroup.objects.get(code="GSO")
        self.template = Asset.objects.create(group=self.gso, department=self.department, name="Rohr")
        _bind(self.job, SyncBinding.ObjectType.ASSET, "GSO_STAMM:T1", self.template)

    def _events(self):
        return list(SyncOutboxEvent.objects.filter(object_type=SyncBinding.ObjectType.ASSET).order_by("pk"))

    def test_new_asset_in_bound_department_is_emitted_with_template_and_abt(self):
        with self.captureOnCommitCallbacks(execute=True):
            Asset.objects.create(group=self.gso, department=self.department, name="Neu", copied_from=self.template)
            Asset.objects.create(group=self.gso, department=self.local, name="Nur lokal")
        events = self._events()
        self.assertEqual(len(events), 1)
        fields = events[0].payload["fields"]
        self.assertEqual(events[0].external_id, "")
        self.assertEqual(fields["department_external_id"], "ABT-1")
        self.assertEqual(fields["copy_from_external_id"], "GSO_STAMM:T1")
        self.assertEqual(fields["group"], "GSO")
        self.assertFalse(fields["placement_unknown"])

    def test_unlinked_member_marks_placement_unknown(self):
        member = Member.objects.create(name="Max", lastname="M")
        with self.captureOnCommitCallbacks(execute=True):
            self.template.member = member
            self.template.save()
        fields = self._events()[-1].payload["fields"]
        self.assertEqual(fields["member_external_id"], "")
        self.assertTrue(fields["placement_unknown"])

    def test_retirement_is_emitted(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.template.status = Asset.Status.RETIRED
            self.template.retired_at = date(2026, 12, 1)
            self.template.retired_reason = "Alter"
            self.template.save()
        event = self._events()[-1]
        self.assertEqual(event.external_id, "GSO_STAMM:T1")
        self.assertEqual(
            (
                event.payload["fields"]["status"],
                event.payload["fields"]["retired_at"],
                event.payload["fields"]["retired_reason"],
            ),
            ("retired", "2026-12-01", "Alter"),
        )
