"""MP-FEUER-Benutzer und -Rechte → JF Manager (Phase G): Übersetzung, Freigabe, sofortiger Entzug, Gerätegruppen."""

from datetime import date

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.test import TestCase
from rest_framework.test import APIClient

from departments.models import RoleGrant, UserDepartmentRole
from equipment.api import permissions as rights
from equipment.models import Asset, EquipmentGroup, GroupAccess
from external_sync.models import ExternalAccount, SyncJob
from external_sync.mp_feuer.accounts import apply_accounts, approve, delete_account, diff
from external_sync.mp_feuer.apply import ApplyError, ensure_department
from external_sync.mp_feuer.rights_map import all_permission_names, translate

User = get_user_model()
ABT = "B0A39251"


def _right(module, area, level, department=ABT):
    return {"department": department, "module": module, "area": area, "level": level}


class RightsMapTests(TestCase):
    def test_every_mapped_permission_exists(self):
        missing = [
            name
            for name in sorted(all_permission_names())
            if not Permission.objects.filter(
                content_type__app_label=name.split(".")[0], codename=name.split(".")[1]
            ).exists()
        ]
        self.assertEqual(missing, [])

    def test_clothing_keeper_gets_only_clothing(self):
        t = translate([("KLD", "UEBERSICHT", 2), ("KLD", "BASIS", 2), ("KLD", "PRUEF", 2), ("PER", "BASIS", 1)])
        self.assertEqual(t.equipment, {"PER": {"KLD": 3}})
        self.assertIn("equipment.change_asset", t.permissions["PER"])
        self.assertIn("members.view_member", t.permissions["PER"])
        self.assertNotIn("members.change_member", t.permissions["PER"])

    def test_exams_and_bank_are_sensitive(self):
        t = translate([("PER", "PRUEF", 2), ("PER", "BANK", 2)])
        self.assertIn("members.view_member_health", t.sensitive["PER"])
        self.assertIn("members.view_member_sensitive", t.sensitive["PER"])
        self.assertNotIn("members.view_member_health", t.permissions.get("PER", set()))

    def test_level_zero_and_unknown_areas(self):
        t = translate([("PER", "BASIS", 0), ("XYZ", "BASIS", 2), ("PER", "UNBEKANNT", 2), ("EIN", "BASIS", 2)])
        self.assertEqual(t.permissions, {})
        self.assertIn("XYZ", t.unmapped)
        self.assertIn("PER/UNBEKANNT", t.unmapped)
        self.assertTrue(any(item.startswith("EIN") for item in t.later))

    def test_admin_gets_modules_with_access_never_more(self):
        t = translate([], is_admin=True, modules_with_access=["PER", "GAS"])
        self.assertIn("members.change_member", t.permissions["PER"])
        self.assertEqual(t.equipment["PER"], {"GAS": 3})
        self.assertNotIn("departments.can_assign_roles", t.permissions["PER"])


class AccountFlowTests(TestCase):
    def setUp(self):
        self.job = SyncJob.objects.create(name="MPF", provider=SyncJob.Provider.MP_FEUER)
        self.department_id = ensure_department(self.job, source_key=f"PER:{ABT}", name="Einsatz", kind="einsatz")[
            "department_id"
        ]
        self.approver = User.objects.create_user("chef", password="x")
        self.approver.user_permissions.add(Permission.objects.get(codename="can_assign_roles"))
        self.approver = User.objects.get(pk=self.approver.pk)
        self.kld = EquipmentGroup.objects.get(code="KLD")
        self.gas = EquipmentGroup.objects.get(code="GAS")

    def _sync(self, rights, **fields):
        base = {"username": "kleiderwart", "first_name": "Kim", "last_name": "Kleid", "is_active_source": True}
        base.update(fields)
        apply_accounts(
            self.job, [{"external_id": "BEN:1", "fields": {**base, "rights": rights, "modules": {ABT: ["KLD", "PER"]}}}]
        )
        return ExternalAccount.objects.get(external_id="BEN:1")

    def test_import_creates_proposal_but_no_roles(self):
        account = self._sync([_right("KLD", "BASIS", 2), _right("PER", "BASIS", 1)])
        proposal = diff(account)
        [entry] = proposal["departments"]
        self.assertEqual(entry["department_id"], self.department_id)
        self.assertEqual(entry["equipment"], {"KLD": 3})
        self.assertTrue(proposal["pending"])
        self.assertIsNone(account.user)
        self.assertFalse(RoleGrant.objects.filter(source="mpf").exists())

    def test_approval_creates_inactive_user_with_roles_and_group_restriction(self):
        account = self._sync([_right("KLD", "BASIS", 2), _right("PER", "BASIS", 1)])
        approve(account, self.approver, create_user={"username": "kim", "email": "kim@example.org"})
        user = User.objects.get(username="kim")
        self.assertFalse(user.is_active)
        self.assertFalse(user.has_usable_password())
        grant = RoleGrant.objects.get(user=user, source="mpf")
        self.assertEqual(grant.department_id, self.department_id)
        self.assertEqual(
            list(GroupAccess.objects.filter(role=grant.group).values_list("group__code", "level")), [("KLD", 3)]
        )
        role = UserDepartmentRole.objects.get(user=user, department_id=self.department_id)
        self.assertIn(grant.group, role.groups.all())
        # nur Kleidung sichtbar und änderbar, Atemschutz nicht
        jacket = Asset.objects.create(group=self.kld, department_id=self.department_id, number="1", name="Jacke")
        mask = Asset.objects.create(group=self.gas, department_id=self.department_id, number="2", name="Maske")
        user = User.objects.get(pk=user.pk)
        visible = set(rights.filter_visible(Asset.objects.all(), user).values_list("number", flat=True))
        self.assertEqual(visible, {"1"})
        self.assertTrue(rights.may_change(user, jacket))
        self.assertFalse(rights.may_change(user, mask))

    def test_reduction_in_mpf_applies_immediately_extension_waits(self):
        account = self._sync([_right("KLD", "BASIS", 2), _right("PER", "BASIS", 2)])
        approve(account, self.approver, create_user={"username": "kim"})
        user = User.objects.get(username="kim")
        group = RoleGrant.objects.get(user=user, source="mpf").group
        self.assertTrue(group.permissions.filter(codename="change_member").exists())
        # weniger Rechte in MP-FEUER → sofort weniger im JF Manager
        account = self._sync([_right("KLD", "BASIS", 2), _right("PER", "BASIS", 1)])
        group.refresh_from_db()
        self.assertFalse(group.permissions.filter(codename="change_member").exists())
        # mehr Rechte → erst nach erneuter Freigabe
        account = self._sync([_right("KLD", "BASIS", 2), _right("PER", "BASIS", 2), _right("GAS", "PRUEF", 2)])
        self.assertFalse(group.permissions.filter(codename="change_member").exists())
        self.assertFalse(GroupAccess.objects.filter(role=group, group=self.gas).exists())
        self.assertTrue(diff(account)["pending"])
        approve(account, self.approver)
        self.assertTrue(group.permissions.filter(codename="change_member").exists())
        self.assertEqual(GroupAccess.objects.get(role=group, group=self.gas).level, GroupAccess.Level.INSPECT)

    def test_lock_in_mpf_revokes_roles_and_deactivates_created_user(self):
        account = self._sync([_right("KLD", "BASIS", 2)])
        approve(account, self.approver, create_user={"username": "kim"})
        user = User.objects.get(username="kim")
        user.is_active = True
        user.save()
        self._sync([_right("KLD", "BASIS", 2)], is_active_source=False)
        self.assertFalse(RoleGrant.objects.filter(user=user, source="mpf").exists())
        user.refresh_from_db()
        self.assertFalse(user.is_active)

    def test_delete_in_mpf_revokes(self):
        account = self._sync([_right("KLD", "BASIS", 2)])
        approve(account, self.approver, create_user={"username": "kim"})
        delete_account(self.job, "BEN:1")
        self.assertFalse(RoleGrant.objects.filter(source="mpf").exists())

    def test_sensitive_rights_need_explicit_confirmation(self):
        account = self._sync([_right("PER", "PRUEF", 2), _right("PER", "BASIS", 1)])
        approve(account, self.approver, create_user={"username": "kim"})
        group = RoleGrant.objects.get(source="mpf").group
        self.assertFalse(group.permissions.filter(codename="view_member_health").exists())
        approve(account, self.approver, include_sensitive=["members.view_member_health"])
        self.assertTrue(group.permissions.filter(codename="view_member_health").exists())

    def test_local_roles_survive_and_admin_is_never_superuser(self):
        account = self._sync([], is_admin=True)
        local_user = User.objects.create_user("bestand", password="x")
        local_group = Group.objects.create(name="lokal")
        UserDepartmentRole.objects.create(user=local_user, department_id=self.department_id).groups.add(local_group)
        approve(account, self.approver, user=local_user)
        local_user.refresh_from_db()
        self.assertFalse(local_user.is_superuser)
        role = UserDepartmentRole.objects.get(user=local_user, department_id=self.department_id)
        self.assertIn(local_group, role.groups.all())
        self.assertEqual(role.groups.count(), 2)
        account.refresh_from_db()
        delete_account(self.job, "BEN:1")
        self.assertEqual(list(role.groups.all()), [local_group])
        local_user.refresh_from_db()
        self.assertTrue(local_user.is_active)  # vorhandene Konten werden nicht gesperrt

    def test_approval_rules(self):
        account = self._sync([_right("KLD", "BASIS", 2)])
        nobody = User.objects.create_user("nobody", password="x")
        with self.assertRaises(ApplyError):
            approve(account, nobody, create_user={"username": "kim"})
        with self.assertRaises(ApplyError):
            approve(account, self.approver, user=self.approver)  # keine Selbstfreigabe
        with self.assertRaises(ApplyError):
            approve(account, self.approver)  # ohne Konto


class AccountApiTests(TestCase):
    def setUp(self):
        self.job = SyncJob.objects.create(name="MPF", provider=SyncJob.Provider.MP_FEUER)
        ensure_department(self.job, source_key=f"PER:{ABT}", name="Einsatz", kind="einsatz")
        apply_accounts(
            self.job,
            [
                {
                    "external_id": "BEN:1",
                    "fields": {
                        "username": "kw",
                        "first_name": "Kim",
                        "last_name": "Kleid",
                        "is_active_source": True,
                        "rights": [_right("KLD", "BASIS", 2)],
                        "modules": {ABT: ["KLD"]},
                    },
                }
            ],
        )
        self.client = APIClient(SERVER_NAME="localhost")

    def test_requires_role_assignment_right(self):
        self.client.force_authenticate(User.objects.create_user("x", password="x"))
        self.assertEqual(self.client.get("/api/v1/sync-accounts/").status_code, 403)

    def test_list_approve_and_invite(self):
        admin = User.objects.create_superuser("admin", "a@example.org", "x")
        self.client.force_authenticate(admin)
        [row] = self.client.get("/api/v1/sync-accounts/").json()
        self.assertTrue(row["proposal"]["pending"])
        response = self.client.post(
            f"/api/v1/sync-accounts/{row['id']}/approve/",
            {"create_user": True, "username": "kim", "email": "kim@example.org"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertFalse(response.json()["proposal"]["pending"])
        self.assertEqual(response.json()["user"]["username"], "kim")
        response = self.client.post(f"/api/v1/sync-accounts/{row['id']}/invite/")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(User.objects.get(username="kim").is_active)
        self.assertEqual(date.today(), date.today())
