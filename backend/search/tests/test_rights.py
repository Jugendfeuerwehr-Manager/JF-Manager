"""A hit is allowed only if the module's own detail page shows this user the same word."""

import json
import string
from io import StringIO
from itertools import permutations
from types import SimpleNamespace

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.cache import cache
from django.core.management import call_command
from django.db import connection
from django.test import TestCase
from rest_framework.test import APIClient

from departments.models import Department, UserDepartmentRole
from departments.role_catalog import ROLE_SPECS
from inventory.api.access import visible_item_department_ids
from members.field_access import FIELD_RIGHTS
from search.access import SearchAccess
from search.providers import providers

from .samples import SAMPLES

PREFIXES = ["".join(pair) for pair in permutations("bgklmnrsw", 2)]


class Words:
    """A different made-up word for every text field."""

    def __init__(self, record):
        self.record = record
        # Letters that never sound alike: otherwise one made-up word would also find the other record.
        self.prefix = PREFIXES[record]
        self.all = {}

    def __call__(self, field):
        number = len(self.all)
        letters = string.ascii_lowercase
        self.all[field] = f"zq{self.prefix}{letters[number]}{letters[-1 - number]}x"
        return self.all[field]

    def number(self, field):
        self.all[field] = f"0{100 + self.record}00{len(self.all):02d}77"
        return self.all[field]


def results(data):
    return [r for group in data["groups"] for r in group["results"]] + data["other_departments"]["results"]


class SearchRightsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_role_templates", stdout=StringIO())
        cls.home = Department.objects.create(name="Heimat", code="HM")
        cls.foreign = Department.objects.create(name="Fremd", code="FR")
        cls.records = []
        for kind, (create, url) in SAMPLES.items():
            for department in (cls.home, cls.foreign):
                words = Words(len(cls.records))
                cls.records.append((kind, create(department, words), words.all, url, department))
        if connection.vendor == "postgresql":
            # Without statistics on the seeded roles every rights query takes 20 ms instead of 1 ms.
            with connection.cursor() as cursor:
                cursor.execute("ANALYZE")

    def setUp(self):
        cache.clear()

    def post(self, client, path="", **body):
        cache.clear()  # the throttle is not under test here
        return client.post(f"/api/v1/search/{path}", body, format="json")

    def client_for(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def assert_no_leak(self, user, contexts):
        """Every word of every field, in every department context; returns the number of hits."""
        client = self.client_for(user)
        hits = 0
        offered = {entry["kind"] for entry in self.post(client, query="zq").json()["kinds"]}
        with_codes = {provider.kind for provider in providers() if any(field.code for field in provider.fields)}
        for kind, record, words, url, _ in self.records:
            detail = client.get(url.format(record.pk))
            shown = json.dumps(detail.json(), ensure_ascii=False) if detail.status_code == 200 else ""
            for field, word in words.items():
                for context in contexts:
                    # One kind at a time: a provider only compares its own fields.
                    data = self.post(client, query=word, kind=kind, department=context).json()
                    found = results(data)
                    label = f"{user.username}: {kind}.{field} in {context}"
                    if word not in shown:
                        self.assertEqual(found, [], label)
                        self.assertFalse(data["other_departments"]["has_more"], label)
                    for result in found:
                        self.assertEqual((result["kind"], result["id"]), (kind, record.pk), label)
                        hits += 1
                if word not in shown and kind in with_codes:
                    scanned = self.post(client, "code/", code=word, department=None).json()
                    self.assertEqual(scanned["results"], [], f"code {user.username}: {kind}.{field}")
            preview = self.post(client, "preview/", kind=kind, id=record.pk)
            # The library answers every staff account; the search offers it only with the module's right.
            expected = kind in offered and detail.status_code == 200
            self.assertEqual(preview.status_code == 200, expected, f"{user.username}: {kind}")
            if preview.status_code != 200:
                continue
            for field, word in words.items():
                if word not in shown:
                    self.assertNotIn(word, preview.content.decode(), f"preview {user.username}: {kind}.{field}")
        return hits

    def test_every_provider_has_a_sample(self):
        self.assertEqual({provider.kind for provider in providers()}, set(SAMPLES))

    def test_anonymous_and_portal_accounts(self):
        portal = get_user_model().objects.create_user("portal", account_kind="portal")
        for client in (APIClient(), self.client_for(portal)):
            for path in ("", "preview/", "recent/", "code/"):
                self.assertIn(self.post(client, path, query="zq", code="zq").status_code, (401, 403))

    def test_without_any_right(self):
        user = get_user_model().objects.create_user("nobody")
        UserDepartmentRole.objects.create(user=user, department=self.home)
        self.assertEqual(self.assert_no_leak(user, [None, self.home.pk]), 0)
        self.assertEqual(self.post(self.client_for(user), query="zq").json()["kinds"], [])

    def test_organisation_scope_alone_finds_nothing(self):
        user = get_user_model().objects.create_user("scope", is_staff=True)
        user.user_permissions.add(Permission.objects.get(codename="can_access_all_departments"))
        self.assertEqual(self.assert_no_leak(user, [None, self.home.pk]), 0)

    def test_every_role_template(self):
        """Templates with the same rights on searchable data behave alike and are tried once."""
        hits = {}
        relevant_rights = {"departments.can_access_all_departments", *FIELD_RIGHTS}
        for provider in providers():
            relevant_rights |= {provider.view_right, *(field.right for field in provider.fields if field.right)}
        distinct = {}
        for spec in ROLE_SPECS:
            relevant = relevant_rights.intersection(spec.permissions)
            distinct.setdefault((spec.scope, frozenset(relevant)), spec)
        for spec in distinct.values():
            user = get_user_model().objects.create_user(spec.key)
            group = Group.objects.get(name=spec.group_name)
            if spec.scope == "organization":
                user.groups.add(group)
            else:
                UserDepartmentRole.objects.create(user=user, department=self.home).groups.add(group)
            with self.subTest(role=spec.key):
                # Searching from one department also covers all others the user may see.
                access = SearchAccess(SimpleNamespace(user=user))
                for right in relevant_rights:
                    self.assertEqual(access.right_ids(right), visible_item_department_ids(user, right), right)
                hits[spec.key] = self.assert_no_leak(user, [self.home.pk])
        # The test would also pass if the search never found anything.
        self.assertGreater(hits["department_youth_director"], 0)
        self.assertGreater(hits["youth_director"], hits["department_youth_director"])

    def test_role_in_one_department_does_not_open_fields_in_the_other(self):
        """Contact right only at home: the e-mail address of a member elsewhere must not match."""
        user = get_user_model().objects.create_user("mixed")
        full = UserDepartmentRole.objects.create(user=user, department=self.home)
        full.groups.add(Group.objects.get(name="jf_role__department_youth_director"))
        limited = UserDepartmentRole.objects.create(user=user, department=self.foreign)
        limited.groups.add(Group.objects.get(name="jf_role__supervisor"))
        self.assertGreater(self.assert_no_leak(user, [None, self.home.pk, self.foreign.pk]), 0)
        email = next(w["email"] for kind, _, w, _, d in self.records if kind == "member" and d == self.foreign)
        self.assertEqual(results(self.post(self.client_for(user), query=email).json()), [])

    def test_superuser_finds_exactly_the_declared_fields(self):
        client = self.client_for(get_user_model().objects.create_superuser("root"))
        expected = {
            "member": {"name", "lastname", "email", "phone", "mobile", "card"},
            "parent": {"name", "lastname", "email", "email2", "phone", "mobile"},
            "item": {"name", "category", "identifier1", "identifier2", "sku"},
            "service": {"topic", "place", "description"},
            "training_session": {"title", "location", "description"},
            "library_block": {"title", "description", "objective", "category", "tag"},
            "order": {"name", "lastname", "notes", "article"},
            "group": {"name"},
            "member_list": {"name", "description"},
            "qualification": {"type", "name", "lastname", "issuer"},
            "special_task": {"task", "name", "lastname"},
            "application": {"applicant"},
            "document_template": {"name", "description", "filename"},
            "attachment": {"name"},
            "operation": {"keyword", "kind", "number", "object", "street", "city", "district"},
            "briefing": {"title", "number", "kind", "place", "topic"},
            "asset": {
                *("asset", "group", "number", "barcode", "barcode2", "inventory", "serial", "plate"),
                *("model", "category", "manufacturer"),
            },
            "asset_set": {"name", "barcode"},
            "workshop": {"name", "description"},
            "contact": {
                *("company", "short", "first", "last", "number", "city", "phone", "mobile", "email"),
                *("person_first", "person_last"),
            },
        }
        for kind, _, words, _, _ in self.records:
            found = {field for field, word in words.items() if results(self.post(client, query=word, kind=kind).json())}
            self.assertEqual(found, expected[kind])
