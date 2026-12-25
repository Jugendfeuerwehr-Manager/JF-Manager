from datetime import date
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.cache import cache
from django.db import connection
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from departments.models import Department, UserDepartmentRole
from inventory.models import Category, Item, ItemVariant
from members.models import Member, Parent
from search.text import fold, phone_token, sound

on_postgres = skipUnless(connection.vendor == "postgresql", "pg_trgm needs PostgreSQL")


class SearchTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.north = Department.objects.create(name="Jugend Nord", code="JN")
        cls.south = Department.objects.create(name="Jugend Süd", code="JS")
        cls.west = Department.objects.create(name="Jugend West", code="JW")
        cls.lena = cls.member("Lena", "Krüger", cls.north, phone="0171 555-0123", email="lena@example.org")
        cls.jonas = cls.member("Jonas", "Krüger", cls.south)
        cls.nils = cls.member("Nils", "Krüger", cls.west)
        clothing = Category.objects.create(name="Kleidung")
        cls.jacket = Item.objects.create(name="Einsatzjacke", category=clothing, department=cls.north)
        cls.jacket.is_variant_parent = True
        cls.jacket.save()
        ItemVariant.objects.create(parent_item=cls.jacket, sku="EJ-152", variant_attributes={"größe": "152"})
        cls.radio = Item.objects.create(name="Funkgerät", category=clothing, identifier2="40012345")
        cls.pipe = Item.objects.create(name="Krümmer", category=clothing, department=cls.north, identifier1="K-1")
        cls.admin = get_user_model().objects.create_superuser("admin")

    @staticmethod
    def member(name, lastname, department=None, **fields):
        record = Member.objects.create(name=name, lastname=lastname, **fields)
        if department:
            record.departments.add(department)
        return record

    def setUp(self):
        cache.clear()

    def staff(self, *departments, rights=("view_member",), name="staff"):
        user = get_user_model().objects.create_user(name)
        for department in departments:
            role = UserDepartmentRole.objects.create(user=user, department=department)
            from django.contrib.auth.models import Group

            group = Group.objects.create(name=f"{name} {department.code}")
            group.permissions.set(Permission.objects.filter(codename__in=rights))
            role.groups.add(group)
        return user

    def call(self, user, path="", status=200, **body):
        client = APIClient()
        client.force_authenticate(user)
        response = client.post(f"/api/v1/search/{path}", body, format="json")
        self.assertEqual(response.status_code, status, response.content)
        return response.json()

    def titles(self, data):
        return [result["title"] for group in data["groups"] for result in group["results"]]

    def other_titles(self, data):
        return [result["title"] for result in data["other_departments"]["results"]]


class MatchingTests(SearchTestCase):
    def search(self, query, **body):
        return self.titles(self.call(self.admin, query=query, **body))

    def test_spelling_and_word_order(self):
        for query in ("krüger lena", "Lena KRUEGER", "  lena   krü ", "krüger, lena".replace(",", "")):
            self.assertEqual(self.search(query), ["Lena Krüger"], query)

    def test_decomposed_umlauts_from_a_file_name_or_mac(self):
        self.assertIn("Lena Krüger", self.search("Lena Kru\u0308ger"))

    def test_wildcards_and_control_characters_are_plain_text(self):
        for query in ("%", "_", "100%", "\\", "' OR 1=1"):
            self.assertEqual(self.search(query), [], query)
        self.assertEqual(self.search("Lena\x1f\tKrüger"), ["Lena Krüger"])

    def test_phone_number_ignores_separators(self):
        for query in ("01715550123", "0171 5550123", "0171/555-0123"):
            self.assertEqual(self.search(query), ["Lena Krüger"], query)

    def test_short_input_matches_word_starts_only(self):
        self.assertEqual(set(self.search("kr")), {"Lena Krüger", "Jonas Krüger", "Nils Krüger", "Krümmer"})
        self.assertEqual(self.search("ug"), [])

    def test_exact_code_comes_first_and_sizes_lead_to_the_article(self):
        data = self.call(self.admin, query="ej-152", module="members")
        self.assertEqual(self.titles(data), ["Einsatzjacke"])
        self.assertTrue(data["groups"][0]["results"][0]["exact_code"])

    def test_current_module_first_but_after_an_exact_code(self):
        self.member("Kim", "K-1")
        order = lambda module, query: [g["kind"] for g in self.call(self.admin, query=query, module=module)["groups"]]  # noqa: E731
        self.assertEqual(order("members", "krü"), ["member", "item"])
        self.assertEqual(order("inventory", "krü"), ["item", "member"])
        self.assertEqual(order("members", "k-1"), ["item", "member"])

    def test_has_more_and_one_kind(self):
        for number in range(6):
            self.member(f"Tom{number}", "Vielfach", self.north)
        group = self.call(self.admin, query="vielfach")["groups"][0]
        self.assertEqual((len(group["results"]), group["has_more"]), (5, True))
        group = self.call(self.admin, query="vielfach", kind="member")["groups"][0]
        self.assertEqual((len(group["results"]), group["has_more"]), (6, False))

    def test_anonymized_members_are_not_found(self):
        self.lena.anonymized_at = timezone.now()
        self.lena.save()
        self.assertEqual(self.search("lena"), [])
        self.call(self.admin, "preview/", status=404, kind="member", id=self.lena.pk)

    def test_invalid_input(self):
        for body in ({}, {"query": " "}, {"query": "a" * 101}, {"query": "a", "department": "x"}):
            self.call(self.admin, status=400, **body)
        self.assertEqual(self.search("lena", kind="unknown"), [])

    def test_names_that_sound_alike(self):
        for name in ("Maier", "Mayr", "Meier"):
            self.member("Kai", name, self.north)
        self.member("Stephan", "Müller-Schmidt", self.north)
        self.assertEqual(self.search("Meier"), ["Kai Meier", "Kai Maier", "Kai Mayr"])  # as entered first
        self.assertEqual(set(self.search("meyer kai")), {"Kai Meier", "Kai Maier", "Kai Mayr"})
        for query in ("Stefan", "Schmitt", "stefan schmid", "Mueller Schmitt"):
            self.assertEqual(self.search(query), ["Stephan Müller-Schmidt"], query)

    def test_sounding_alike_is_for_longer_names_of_persons_only(self):
        self.member("Ute", "Maier", self.north)
        Item.objects.create(name="Maier-Koffer", category=self.radio.category)
        for query in ("mey", "eier", "meier1"):
            self.assertEqual(self.search(query), [], query)
        self.assertEqual(self.search("Meier"), ["Ute Maier"])

    def test_names_that_sound_alike_respect_departments(self):
        self.member("Ute", "Maier", self.south)
        self.member("Uwe", "Maier", self.west)
        data = self.call(self.staff(self.north, self.south), query="Meier", department=self.north.pk)
        self.assertEqual((self.titles(data), self.other_titles(data)), ([], ["Ute Maier"]))

    @on_postgres
    def test_list_of_real_typing_errors(self):
        category = self.radio.category
        for name in ("Schneider", "Zimmermann", "Hartmann", "Wagner", "Fischer", "Becker", "Neumann"):
            self.member("Kim", name, self.north)
        for name in ("Leitkegel", "Jugendfeuerwehrhelm", "Erste-Hilfe-Rucksack", "Handschuhe", "Rettungsdecke"):
            Item.objects.create(name=name, category=category)
        for query, title in (
            ("Schnieder", "Kim Schneider"),
            ("Schneidr", "Kim Schneider"),
            ("Zimermann", "Kim Zimmermann"),
            ("Zimmerman", "Kim Zimmermann"),
            ("Hartmnan", "Kim Hartmann"),
            ("Wagnre", "Kim Wagner"),
            ("Fishcer", "Kim Fischer"),
            ("Beker", "Kim Becker"),
            ("Neuman", "Kim Neumann"),
            ("Lenna Krüger", "Lena Krüger"),
            ("Leitkegl", "Leitkegel"),
            ("Leitkgeel", "Leitkegel"),
            ("Jugendfeuerwehrhlem", "Jugendfeuerwehrhelm"),
            ("Rucksak", "Erste-Hilfe-Rucksack"),
            ("Handschue", "Handschuhe"),
            ("Retungsdecke", "Rettungsdecke"),
            ("Funkgeret", "Funkgerät"),
        ):
            with self.subTest(query):
                self.assertEqual(self.search(query)[:1], [title])

    @on_postgres
    def test_typing_errors(self):
        self.assertEqual(self.search("Einsatzjake"), ["Einsatzjacke"])
        self.assertIn("Lena Krüger", self.search("lena kruger"))
        self.assertEqual(self.search("xylophon"), [])

    @on_postgres
    def test_indexes_match_the_search_expression(self):
        with connection.cursor() as cursor:
            cursor.execute("SELECT indexname FROM pg_indexes WHERE indexname LIKE 'search_%'")
            names = {row[0] for row in cursor.fetchall()}
            self.assertIn("search_members_member_lastname", names)
            self.assertIn("search_inventory_itemvariant_sku", names)
            cursor.execute("SET LOCAL enable_seqscan = off")
        from search.text import Folded, Sounding

        plan = Member.objects.alias(text=Folded("lastname")).filter(text__contains="krueger").explain()
        self.assertIn("search_members_member_lastname", plan)
        plan = Member.objects.alias(text=Sounding("lastname")).filter(text__contains=" krueger").explain()
        self.assertIn("search_members_member_lastname_sound", plan)

    def test_sound(self):
        for names in (
            "Meier Maier Mayer Meyer Mayr",
            "Schmidt Schmitt Schmid",
            "Stefan Stephan",
            "Christian Kristian",
            "Hoffmann Hofmann",
            "Rohde Rode Rhode",
            "Philipp Filip",
            "Häuser Heuser",
            "Lucas Lukas",
        ):
            self.assertEqual(len({sound(fold(name)) for name in names.split()}), 1, names)
        self.assertNotEqual(sound("becker"), sound("bäcker"))

    def test_fold(self):
        self.assertEqual(fold("Größe ÄÖÜ"), "groesse aeoeue")
        self.assertEqual((phone_token("0171/55"), phone_token("abc1")), ("017155", ""))


class DepartmentTests(SearchTestCase):
    def test_hits_in_other_departments_are_listed_separately(self):
        user = self.staff(self.north, self.south)
        data = self.call(user, query="krüger", department=self.north.pk)
        self.assertEqual(self.titles(data), ["Lena Krüger"])
        self.assertEqual(self.other_titles(data), ["Jonas Krüger"])
        other = data["other_departments"]["results"][0]
        self.assertEqual(other["open_in"], {"id": self.south.pk, "name": "Jugend Süd"})
        self.assertIsNone(data["groups"][0]["results"][0]["open_in"])

    def test_no_trace_of_departments_without_the_right(self):
        user = self.staff(self.north)
        UserDepartmentRole.objects.create(user=user, department=self.south)  # assigned, but no right there
        for query in ("krüger", "jonas", "nils"):
            data = self.call(user, query=query, department=self.north.pk)
            self.assertEqual(data["other_departments"], {"has_more": False, "results": []})
        self.call(user, "preview/", status=404, kind="member", id=self.jonas.pk, department=self.north.pk)

    def test_module_right_only_elsewhere(self):
        user = self.staff(self.south)
        UserDepartmentRole.objects.create(user=user, department=self.north)
        data = self.call(user, query="krüger", department=self.north.pk)
        self.assertEqual((self.titles(data), self.other_titles(data)), ([], ["Jonas Krüger"]))

    def test_all_departments_needs_no_second_list(self):
        data = self.call(self.admin, query="krüger")
        self.assertEqual(len(self.titles(data)), 3)
        self.assertEqual(self.other_titles(data), [])

    def test_shared_member_is_listed_once_and_names_only_permitted_departments(self):
        self.lena.departments.add(self.south, self.west)
        user = self.staff(self.north, self.south)
        data = self.call(user, query="lena", department=self.north.pk)
        self.assertEqual((self.titles(data), self.other_titles(data)), (["Lena Krüger"], []))
        names = [department["name"] for department in data["groups"][0]["results"][0]["departments"]]
        self.assertEqual(names, ["Jugend Nord", "Jugend Süd"])

    def test_member_without_department_opens_in_all_departments(self):
        self.member("Ohne", "Abteilung")
        data = self.call(self.admin, query="ohne", department=self.north.pk)
        self.assertEqual(data["other_departments"]["results"][0]["open_in"], {"id": None, "name": "Alle Abteilungen"})

    def test_foreign_or_unknown_department_is_refused(self):
        user = self.staff(self.north)
        self.call(user, status=403, query="nils", department=self.west.pk)
        self.call(user, status=403, query="nils", department=99999)

    def test_opening_context_shows_the_record(self):
        user = self.staff(self.north, self.south, rights=("view_member", "view_item", "view_parent"))
        parent = Parent.objects.create(name="Martina", lastname="Krüger")
        parent.children.add(self.jonas)
        client = APIClient()
        client.force_authenticate(user)
        urls = {"member": "members", "parent": "parents", "item": "inventory/items"}
        found = self.call(user, query="krüger", department=self.north.pk)["other_departments"]["results"]
        self.assertEqual({result["kind"] for result in found}, {"member", "parent"})
        for result in found:
            url = f"/api/v1/{urls[result['kind']]}/{result['id']}/?department={result['open_in']['id']}"
            self.assertEqual(client.get(url).status_code, 200)


class CodeTests(SearchTestCase):
    def scan(self, user, code, **body):
        return self.call(user, "code/", code=code, **body)["results"]

    def test_only_the_whole_code_counts(self):
        self.assertEqual([r["title"] for r in self.scan(self.admin, " 40012345 ")], ["Funkgerät"])
        self.assertEqual([r["title"] for r in self.scan(self.admin, "ej-152")], ["Einsatzjacke"])
        for code in ("4001234", "Funkgerät", "krüger", "%", "unbekannt"):
            self.assertEqual(self.scan(self.admin, code), [], code)

    def test_every_record_with_the_code_current_department_first(self):
        Item.objects.create(name="Axt", category=self.radio.category, department=self.south, identifier1="K-1")
        user = self.staff(self.north, self.south, rights=("view_item",))
        found = self.scan(user, "K-1", department=self.north.pk)
        self.assertEqual([r["title"] for r in found], ["Krümmer", "Axt"])
        self.assertIsNone(found[0]["open_in"])
        self.assertEqual(found[1]["open_in"], {"id": self.south.pk, "name": "Jugend Süd"})

    def test_nothing_from_foreign_departments_or_without_the_right(self):
        self.assertEqual(self.scan(self.staff(self.west, rights=("view_item",), name="west"), "K-1"), [])
        self.assertEqual(self.scan(self.staff(self.north, name="members"), "K-1"), [])
        self.call(self.staff(self.north, name="north"), "code/", status=403, code="K-1", department=self.west.pk)

    def test_card_number_needs_its_field_right(self):
        self.lena.identityCardNumber = "A-77"
        self.lena.save()
        self.assertEqual(self.scan(self.staff(self.north), "A-77"), [])
        allowed = self.staff(self.north, rights=("view_member", "view_member_sensitive"), name="leader")
        self.assertEqual([r["title"] for r in self.scan(allowed, "A-77")], ["Lena Krüger"])

    def test_invalid_code(self):
        for body in ({}, {"code": " "}, {"code": "1" * 101}):
            self.call(self.admin, "code/", status=400, **body)


class PreviewTests(SearchTestCase):
    def preview(self, user, record, kind="member"):
        return self.call(user, "preview/", kind=kind, id=record.pk)

    def test_birthday_never_appears_and_contact_needs_its_right(self):
        self.lena.birthday = date(2012, 5, 3)
        self.lena.save()
        data = self.preview(self.admin, self.lena)
        self.assertNotIn("2012", str(data))
        self.assertIn("Mobil" if self.lena.mobile else "Telefon", [fact["label"] for fact in data["facts"]])
        self.assertIn("call", [step["key"] for step in data["actions"]])
        limited = self.preview(self.staff(self.north), self.lena)
        self.assertNotIn("0171", str(limited))
        self.assertEqual(limited["actions"], [])

    def test_actions_follow_the_right_in_the_members_department(self):
        user = self.staff(self.north, rights=("view_member", "change_member", "add_transaction"))
        self.assertEqual([a["key"] for a in self.preview(user, self.lena)["actions"]], ["lend", "edit"])

    def test_stock_only_with_its_right(self):
        labels = lambda user: [f["label"] for f in self.preview(user, self.jacket, "item")["facts"]]  # noqa: E731
        self.assertIn("Verfügbar", labels(self.admin))
        self.assertNotIn("Verfügbar", labels(self.staff(self.north, rights=("view_item",))))

    def test_parent_names_only_visible_children(self):
        parent = Parent.objects.create(name="Martina", lastname="Krüger", mobile="0171 1")
        parent.children.add(self.lena, self.nils)
        user = self.staff(self.north, rights=("view_member", "view_parent"))
        data = self.preview(user, parent, "parent")
        self.assertIn("Lena", data["subtitle"])
        self.assertNotIn("Nils", str(data))
        without_members = self.staff(self.north, rights=("view_parent",), name="parents-only")
        self.assertNotIn("Lena", str(self.preview(without_members, parent, "parent")))

    def test_recent_drops_what_is_no_longer_visible(self):
        user = self.staff(self.north)
        items = [{"kind": "member", "id": pk} for pk in (self.nils.pk, self.lena.pk, 99999)]
        items.append({"kind": "item", "id": self.jacket.pk})
        data = self.call(user, "recent/", items=items)
        self.assertEqual([result["title"] for result in data["results"]], ["Lena Krüger"])

    def test_throttle(self):
        from unittest import mock

        from search.api.viewsets.search import SearchThrottle

        with mock.patch.object(SearchThrottle, "rate", "2/min"):
            self.call(self.admin, query="lena")
            self.call(self.admin, query="lena")
            self.call(self.admin, status=429, query="lena")

    def test_query_count_does_not_grow_with_hits(self):
        client = APIClient()
        client.force_authenticate(self.admin)

        def count():
            from django.test.utils import CaptureQueriesContext

            with CaptureQueriesContext(connection) as queries:
                client.post("/api/v1/search/", {"query": "vielfach", "department": self.north.pk}, format="json")
            return len(queries)

        self.member("Tom", "Vielfach", self.north)
        count()  # fills the caches of the first request
        first = count()
        for number in range(4):
            self.member(f"Tom{number}", "Vielfach", self.north)
        self.assertEqual(count(), first)
