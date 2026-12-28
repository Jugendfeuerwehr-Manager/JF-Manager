"""Several groups per member (issue #76): policy, group service, member API. Fictional data."""

from django.contrib.auth import get_user_model
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase
from rest_framework.exceptions import ValidationError
from rest_framework.test import APITestCase

from departments.models import Department
from members.models import Group, GroupPolicy, Member
from members.services import groups as service
from membership.tests.test_lifecycle import role

User = get_user_model()


def member(name, *departments, groups=()):
    row = Member.objects.create(name=name, lastname="Muster")
    row.departments.add(*departments)
    row.groups.add(*groups)
    return row


class GroupPolicyTests(TestCase):
    def setUp(self):
        self.mitte = Department.objects.create(name="Mitte", code="gp-mitte")
        self.nord = Department.objects.create(name="Nord", code="gp-nord")

    def test_without_any_row_one_group_applies(self):
        self.assertEqual(service.policy_map([self.mitte.pk]), {None: False, self.mitte.pk: False})

    def test_department_row_wins_over_organisation_row(self):
        GroupPolicy.objects.create(department=None, allow_multiple_groups=True)
        GroupPolicy.objects.create(department=self.nord, allow_multiple_groups=False)
        policies = service.policy_map([self.mitte.pk, self.nord.pk])
        self.assertTrue(policies[self.mitte.pk])
        self.assertFalse(policies[self.nord.pk])
        self.assertTrue(policies[None])


class GroupServiceTests(TestCase):
    def setUp(self):
        self.mitte = Department.objects.create(name="Mitte", code="gs-mitte")
        self.nord = Department.objects.create(name="Nord", code="gs-nord")
        self.dienst = Group.objects.create(name="Dienstbetrieb", department=self.mitte)
        self.spange = Group.objects.create(name="Leistungsspange", department=self.mitte)
        self.nord_group = Group.objects.create(name="Gruppe Nord", department=self.nord)
        self.mia = member("Mia", self.mitte, groups=[self.dienst])

    def groups_of(self, row):
        return set(row.groups.values_list("name", flat=True))

    def test_one_group_only_rejects_a_second_group_and_never_moves(self):
        with self.assertRaises(ValidationError) as caught:
            service.change_groups(self.mia, add=[self.spange])
        self.assertEqual(caught.exception.get_codes(), {"groups": service.SINGLE_GROUP_ONLY})
        self.assertEqual(self.groups_of(self.mia), {"Dienstbetrieb"})

    def test_a_move_is_add_plus_remove(self):
        service.change_groups(self.mia, add=[self.spange], remove=[self.dienst])
        self.assertEqual(self.groups_of(self.mia), {"Leistungsspange"})

    def test_several_groups_where_the_department_allows_it(self):
        GroupPolicy.objects.create(department=self.mitte, allow_multiple_groups=True)
        service.change_groups(self.mia, add=[self.spange])
        self.assertEqual(self.groups_of(self.mia), {"Dienstbetrieb", "Leistungsspange"})

    def test_group_of_a_foreign_department_is_rejected(self):
        with self.assertRaises(ValidationError) as caught:
            service.set_groups(self.mia, [self.nord_group])
        self.assertEqual(caught.exception.get_codes(), {"groups": service.FOREIGN_DEPARTMENT})

    def test_one_group_per_department_for_a_member_in_two_departments(self):
        self.mia.departments.add(self.nord)
        service.set_groups(self.mia, [self.dienst, self.nord_group])
        self.assertEqual(self.groups_of(self.mia), {"Dienstbetrieb", "Gruppe Nord"})

    def test_leaving_a_department_drops_its_groups_only(self):
        central = Group.objects.create(name="Zentral")
        self.mia.departments.add(self.nord)
        self.mia.groups.add(self.nord_group, central)
        self.mia.departments.remove(self.nord)
        service.prune_foreign_groups(self.mia)
        self.assertEqual(self.groups_of(self.mia), {"Dienstbetrieb", "Zentral"})

    def test_members_in_groups_lists_a_member_of_two_groups_once(self):
        GroupPolicy.objects.create(department=self.mitte, allow_multiple_groups=True)
        self.mia.groups.add(self.spange)
        ben = member("Ben", self.mitte, groups=[self.spange])
        rows = list(service.members_in_groups([self.dienst.pk, self.spange.pk]).order_by("name"))
        self.assertEqual(rows, [ben, self.mia])

    def test_sync_replaces_in_single_mode_and_adds_in_multiple_mode(self):
        service.assign_synced_group(self.mia, self.spange)
        self.assertEqual(self.groups_of(self.mia), {"Leistungsspange"})
        GroupPolicy.objects.create(department=self.mitte, allow_multiple_groups=True)
        service.assign_synced_group(self.mia, self.dienst)
        self.assertEqual(self.groups_of(self.mia), {"Dienstbetrieb", "Leistungsspange"})

    def test_conflicts_name_members_in_several_groups(self):
        GroupPolicy.objects.create(department=self.mitte, allow_multiple_groups=True)
        self.mia.groups.add(self.spange)
        member("Ben", self.mitte, groups=[self.spange])
        self.assertEqual(list(service.conflicts_when_single(self.mitte.pk)), [self.mia])
        self.assertEqual(list(service.conflicts_when_single(None)), [])


class MemberGroupApiTests(APITestCase):
    def setUp(self):
        self.mitte = Department.objects.create(name="Mitte", code="ga-mitte")
        self.nord = Department.objects.create(name="Nord", code="ga-nord")
        self.dienst = Group.objects.create(name="Dienstbetrieb", department=self.mitte)
        self.spange = Group.objects.create(name="Leistungsspange", department=self.mitte)
        self.nord_group = Group.objects.create(name="Gruppe Nord", department=self.nord)
        self.mia = member("Mia", self.mitte, groups=[self.dienst])
        self.url = f"/api/v1/members/{self.mia.pk}/groups/"

    def user(self, name, department, *codenames):
        user = User.objects.create_user(name, password="x")
        role(user, department, *codenames)
        return user

    def editor(self):
        return self.user("pflege", self.mitte, "view_member", "change_member")

    def test_anonymous_is_rejected(self):
        self.assertIn(self.client.post(self.url, {"add": [self.spange.pk]}, format="json").status_code, (401, 403))

    def test_missing_right_is_refused(self):
        self.client.force_authenticate(self.user("leser", self.mitte, "view_member"))
        response = self.client.post(self.url, {"add": [self.spange.pk], "remove": [self.dienst.pk]}, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(set(self.mia.groups.all()), {self.dienst})

    def test_foreign_department_does_not_reach_the_member(self):
        self.client.force_authenticate(self.user("nord", self.nord, "view_member", "change_member"))
        response = self.client.post(self.url, {"add": [self.nord_group.pk]}, format="json")
        self.assertIn(response.status_code, (403, 404))
        self.assertEqual(set(self.mia.groups.all()), {self.dienst})

    def test_editor_moves_and_single_mode_refuses_a_plain_add(self):
        self.client.force_authenticate(self.editor())
        response = self.client.post(self.url, {"add": [self.spange.pk]}, format="json")
        self.assertEqual(response.status_code, 400)
        response = self.client.post(self.url, {"add": [self.spange.pk], "remove": [self.dienst.pk]}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual([row["name"] for row in response.json()], ["Leistungsspange"])

    def test_editor_adds_a_second_group_where_allowed(self):
        GroupPolicy.objects.create(department=self.mitte, allow_multiple_groups=True)
        self.client.force_authenticate(self.editor())
        response = self.client.post(self.url, {"add": [self.spange.pk]}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual({row["name"] for row in response.json()}, {"Dienstbetrieb", "Leistungsspange"})

    def test_group_of_a_department_without_the_right_is_refused(self):
        self.mia.departments.add(self.nord)
        self.client.force_authenticate(self.editor())
        response = self.client.post(self.url, {"add": [self.nord_group.pk]}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_form_clears_groups_with_an_empty_json_list_in_multipart(self):
        self.client.force_authenticate(self.editor())
        response = self.client.patch(f"/api/v1/members/{self.mia.pk}/", {"groups": "[]"}, format="multipart")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertFalse(self.mia.groups.exists())

    def test_form_rejects_two_groups_in_single_mode_and_foreign_groups(self):
        self.client.force_authenticate(self.editor())
        for ids in ([self.dienst.pk, self.spange.pk], [self.nord_group.pk]):
            response = self.client.patch(f"/api/v1/members/{self.mia.pk}/", {"groups": ids}, format="json")
            self.assertEqual(response.status_code, 400, response.content)
        self.assertEqual(set(self.mia.groups.all()), {self.dienst})

    def test_list_returns_all_groups_and_filters_by_any_of_them(self):
        GroupPolicy.objects.create(department=self.mitte, allow_multiple_groups=True)
        self.mia.groups.add(self.spange)
        self.client.force_authenticate(self.editor())
        rows = self.client.get("/api/v1/members/", {"group": self.spange.pk}).json()["results"]
        self.assertEqual([row["name"] for row in rows], ["Mia"])
        self.assertEqual({group["name"] for group in rows[0]["groups"]}, {"Dienstbetrieb", "Leistungsspange"})


class CopyGroupMigrationTests(TransactionTestCase):
    migrate_from = ("members", "0044_member_groups_and_policy")
    migrate_to = ("members", "0045_copy_member_group_to_groups")

    def test_copies_the_group_and_restores_the_lowest_one_backwards(self):
        executor = MigrationExecutor(connection)
        leaves = executor.loader.graph.leaf_nodes()
        self.addCleanup(lambda: MigrationExecutor(connection).migrate(leaves))
        executor.migrate([self.migrate_from])
        apps = executor.loader.project_state([self.migrate_from]).apps
        OldGroup = apps.get_model("members", "Group")
        OldMember = apps.get_model("members", "Member")
        first = OldGroup.objects.create(name="Gruppe 1")
        second = OldGroup.objects.create(name="Gruppe 2")
        with_group = OldMember.objects.create(name="Mia", lastname="Muster", group=first)
        without = OldMember.objects.create(name="Ben", lastname="Muster")

        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        executor.migrate([self.migrate_to])
        apps = executor.loader.project_state([self.migrate_to]).apps
        NewMember = apps.get_model("members", "Member")
        self.assertEqual(list(NewMember.objects.get(pk=with_group.pk).groups.values_list("pk", flat=True)), [first.pk])
        self.assertFalse(NewMember.objects.get(pk=without.pk).groups.exists())
        NewMember.objects.get(pk=with_group.pk).groups.add(second.pk)

        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        executor.migrate([self.migrate_from])
        apps = executor.loader.project_state([self.migrate_from]).apps
        self.assertEqual(apps.get_model("members", "Member").objects.get(pk=with_group.pk).group_id, first.pk)
