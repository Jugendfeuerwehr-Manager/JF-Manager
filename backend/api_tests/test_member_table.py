"""Issue #70: column filters, sorting, qualification states and export of the member table. Fictional data."""

from datetime import timedelta
from io import BytesIO

from dateutil.relativedelta import relativedelta
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group as AuthGroup
from django.contrib.auth.models import Permission
from django.utils import timezone
from openpyxl import load_workbook
from rest_framework.test import APITestCase

from departments.models import Department, UserDepartmentRole
from members.models import Group, Member, MemberFieldDefinition, Parent, Status
from qualifications.models import Qualification, QualificationType

URL = "/api/v1/members/"
User = get_user_model()


def role(name, *permissions):
    group = AuthGroup.objects.create(name=name)
    for permission in permissions:
        app_label, codename = permission.split(".")
        group.permissions.add(Permission.objects.get(content_type__app_label=app_label, codename=codename))
    return group


class MemberTableTests(APITestCase):
    def setUp(self):
        self.today = timezone.localdate()
        self.a = Department.objects.create(name="A", code="mt-a")
        self.b = Department.objects.create(name="B", code="mt-b")
        self.active = Status.objects.create(name="Aktiv")
        self.trial = Status.objects.create(name="Probe")
        self.blue = Group.objects.create(name="Blau")
        # Ben turns 13 tomorrow, so he is still 12; Anna turned 12 today.
        self.anna = self.member("Anna", self.a, birthday=self.today - relativedelta(years=12), city="Musterstadt")
        self.ben = self.member(
            "Ben", self.a, birthday=self.today - relativedelta(years=13) + timedelta(days=1), status=self.active
        )
        self.cem = self.member("Cem", self.b, birthday=self.today - relativedelta(years=16), city="Beispielheim")
        self.dana = self.member("Dana", self.b, status=self.trial, gender="female")
        self.anna.groups.add(self.blue)
        self.admin = User.objects.create_superuser("org", password="x")
        self.client.force_authenticate(self.admin)

    def member(self, name, department, **values):
        member = Member.objects.create(name=name, lastname="Beispiel", **values)
        member.departments.add(department)
        return member

    def staff(self, **rights):
        """Account with roles ``a``/``b`` holding the given permissions besides reading members."""
        user = User.objects.create_user(f"staff{User.objects.count()}", password="x")
        for code, permissions in rights.items():
            assignment = UserDepartmentRole.objects.create(user=user, department=getattr(self, code))
            assignment.groups.add(role(f"r{AuthGroup.objects.count()}", "members.view_member", *permissions))
        self.client.force_authenticate(user)

    def names(self, **params):
        response = self.client.get(URL, {key.replace("__", "."): value for key, value in params.items()})
        self.assertEqual(response.status_code, 200, response.data)
        return [row["name"] for row in response.data["results"]]

    def status_code(self, **params):
        return self.client.get(URL, {key.replace("__", "."): value for key, value in params.items()}).status_code

    # Age

    def test_age_filter_uses_whole_years(self):
        self.assertEqual(self.names(age__min="12", age__max="12"), ["Anna", "Ben"])
        self.assertEqual(self.names(age__min="13"), ["Cem"])
        self.assertEqual(self.names(age__set="false"), ["Dana"])

    def test_age_order_reveals_no_birthday_within_one_year(self):
        # Ben is older by days, but both are 12: the name decides, in both directions.
        self.assertEqual(self.names(ordering="age"), ["Anna", "Ben", "Cem", "Dana"])
        self.assertEqual(self.names(ordering="-age"), ["Cem", "Anna", "Ben", "Dana"])

    # Plain columns

    def test_choice_filters_accept_several_values(self):
        self.assertEqual(self.names(status=f"{self.active.pk},{self.trial.pk}"), ["Ben", "Dana"])
        self.assertEqual(self.names(status__set="false"), ["Anna", "Cem"])
        self.assertEqual(self.names(group=str(self.blue.pk)), ["Anna"])
        self.assertEqual(self.names(group__set="false"), ["Ben", "Cem", "Dana"])
        self.assertEqual(self.names(departments=str(self.b.pk)), ["Cem", "Dana"])
        self.assertEqual(self.names(gender="female,diverse"), ["Dana"])

    def test_text_and_presence_filters(self):
        self.assertEqual(self.names(city="muster"), ["Anna"])
        self.assertEqual(self.names(city__set="false"), ["Ben", "Dana"])
        parent = Parent.objects.create(name="Eva", lastname="Beispiel")
        parent.children.add(self.cem)
        self.assertEqual(self.names(parents__set="true"), ["Cem"])

    def test_order_puts_missing_values_last(self):
        self.assertEqual(self.names(ordering="city")[:2], ["Cem", "Anna"])
        self.assertEqual(self.names(ordering="-status")[:2], ["Dana", "Ben"])
        self.assertEqual(self.names(ordering="group")[0], "Anna")
        self.assertEqual(self.names(ordering="unknown"), ["Anna", "Ben", "Cem", "Dana"])

    def test_invalid_values_are_rejected(self):
        for name, value in (
            ("age__min", "zwölf"),
            ("status", "1;2"),
            ("status__set", "vielleicht"),
            ("gender", "x"),
            ("joined__min", "2024-13-01"),
            ("qualification__1", "maybe"),
            ("qualification__x", "valid"),
            ("extra__unbekannt", "1"),
        ):
            self.assertEqual(self.status_code(**{name: value}), 400, name)

    # Rights

    def test_filter_and_order_on_contact_data_need_the_contact_right(self):
        self.staff(a=["members.view_member_contact"], b=[])
        self.assertEqual(self.names(city="e"), ["Anna"])
        self.assertEqual(self.names(city__set="false"), ["Ben"])
        # Cem's city stays hidden, so he sorts like a member without one.
        self.assertEqual(self.names(ordering="city"), ["Anna", "Ben", "Cem", "Dana"])

    def test_search_matches_protected_fields_only_where_they_are_visible(self):
        Member.objects.filter(pk=self.anna.pk).update(email="mueller@example.org", identityCardNumber="JF-77")
        Member.objects.filter(pk=self.cem.pk).update(email="mueller2@example.org", identityCardNumber="JF-78")
        self.staff(a=["members.view_member_contact"], b=[])
        self.assertEqual(self.names(search="mueller"), ["Anna"])
        self.assertEqual(self.names(search="JF-7"), [])
        # Every term has to match, in whichever field.
        self.assertEqual(self.names(search="anna mueller"), ["Anna"])
        self.assertEqual(self.names(search="cem mueller"), [])
        self.staff(a=[], b=["members.view_member_sensitive"])
        self.assertEqual(self.names(search="mueller"), [])
        self.assertEqual(self.names(search="JF-7"), ["Cem"])
        self.assertEqual(self.names(search="ann"), ["Anna"])
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.names(search="mueller"), ["Anna", "Cem"])

    def test_swimming_filter_needs_the_sensitive_right(self):
        Member.objects.update(canSwimm=True)
        self.staff(a=[])
        self.assertEqual(self.names(canSwimm="true"), [])
        self.assertEqual(self.names(canSwimm="false"), [])
        response = self.client.get(URL, {"include": "canSwimm"})
        self.assertNotIn("canSwimm", response.data["results"][0])

    def test_filters_never_reach_foreign_departments(self):
        self.staff(a=[])
        self.assertEqual(self.names(departments=str(self.b.pk)), [])
        self.assertEqual(self.names(age__min="0"), ["Anna", "Ben"])

    def test_member_right_reads_the_stages_for_the_filter_but_changes_none(self):
        foreign = Status.objects.create(name="Nur B", department=self.b)
        self.staff(a=[])
        response = self.client.get("/api/v1/statuses/")
        self.assertEqual([row["name"] for row in response.data["results"]], ["Aktiv", "Probe"])
        self.assertEqual(self.client.get(f"/api/v1/statuses/{foreign.pk}/").status_code, 404)
        self.assertEqual(self.client.post("/api/v1/statuses/", {"name": "X"}).status_code, 403)
        self.assertEqual(self.client.delete(f"/api/v1/statuses/{self.active.pk}/").status_code, 403)
        self.client.force_authenticate(User.objects.create_user("ohne", password="x"))
        self.assertEqual(self.client.get("/api/v1/statuses/").status_code, 403)

    def test_requires_login_and_the_member_right(self):
        self.client.force_authenticate(None)
        self.assertIn(self.status_code(age__min="1"), (401, 403))
        self.client.force_authenticate(User.objects.create_user("ohne", password="x"))
        self.assertEqual(self.status_code(age__min="1"), 403)

    # Qualifications

    def qualify(self):
        self.basic = QualificationType.objects.create(name="Truppmann")
        self.lead = QualificationType.objects.create(name="Truppführer")
        self.aid = QualificationType.objects.create(name="Erste Hilfe", expires=True, validity_period=24)
        self.lead.includes.add(self.basic)
        start = self.today - timedelta(days=700)

        def hold(member, kind, days=None):
            expires = None if days is None else self.today + timedelta(days=days)
            Qualification.objects.create(type=kind, member=member, date_acquired=start, date_expires=expires)

        hold(self.anna, self.basic)
        hold(self.cem, self.lead)
        hold(self.anna, self.aid, 200)
        hold(self.ben, self.aid, 10)
        hold(self.cem, self.aid, -1)

    def by_qualification(self, kind, state):
        return self.names(**{f"qualification__{kind.pk}": state})

    def test_qualification_filter_states(self):
        self.qualify()
        self.assertEqual(self.by_qualification(self.aid, "valid"), ["Anna", "Ben"])
        self.assertEqual(self.by_qualification(self.aid, "expiring"), ["Ben"])
        self.assertEqual(self.by_qualification(self.aid, "expired"), ["Cem"])
        self.assertEqual(self.by_qualification(self.aid, "missing"), ["Cem", "Dana"])

    def combined(self, *kinds, **params):
        ids = ",".join(str(kind.pk) for kind in kinds)
        return self.names(qualifications=ids, **{f"qualifications__{key}": value for key, value in params.items()})

    def test_several_qualifications_combine_with_a_state(self):
        self.qualify()
        self.assertEqual(self.combined(self.basic, self.aid), ["Anna", "Ben", "Cem"])
        self.assertEqual(self.combined(self.basic, self.aid, match="all"), ["Anna"])
        self.assertEqual(self.combined(self.basic, self.aid, state="missing"), ["Ben", "Cem", "Dana"])
        self.assertEqual(self.combined(self.basic, self.aid, state="missing", match="all"), ["Dana"])
        self.assertEqual(self.combined(self.basic, self.aid, state="expired"), ["Cem"])

    def test_state_without_a_choice_covers_every_qualification(self):
        self.qualify()
        self.assertEqual(self.combined(state="valid"), ["Anna", "Ben", "Cem"])
        self.assertEqual(self.combined(state="missing"), ["Dana"])
        self.assertEqual(self.combined(state="expiring"), ["Ben"])
        Qualification.objects.all().delete()
        self.assertEqual(self.combined(state="missing"), ["Anna", "Ben", "Cem", "Dana"])
        self.assertEqual(self.combined(state="valid"), [])

    def test_days_widen_the_expiry_window(self):
        self.qualify()
        single = f"qualification__{self.aid.pk}"
        self.assertEqual(self.combined(self.aid, state="expiring", days="9"), [])
        self.assertEqual(self.combined(self.aid, state="expiring", days="200"), ["Anna", "Ben"])
        self.assertEqual(self.names(**{single: "expiring", f"{single}__days": "200"}), ["Anna", "Ben"])
        for value in ("0", "731", "bald"):
            self.assertEqual(self.status_code(qualifications__state="expiring", qualifications__days=value), 400)
        self.assertEqual(self.status_code(qualifications__state="vielleicht"), 400)
        self.assertEqual(self.status_code(qualifications="1", qualifications__match="none"), 400)
        self.assertEqual(self.status_code(qualifications="1;2"), 400)

    def test_combined_filter_skips_members_with_hidden_qualifications(self):
        self.qualify()
        self.staff(a=["qualifications.view_qualification"], b=[])
        self.assertEqual(self.combined(self.lead, self.aid, state="missing"), ["Anna", "Ben"])
        self.assertEqual(self.combined(self.lead), [])

    def test_higher_qualification_counts_for_the_included_one(self):
        self.qualify()
        self.assertEqual(self.by_qualification(self.basic, "valid"), ["Anna", "Cem"])
        self.assertEqual(self.by_qualification(self.lead, "valid"), ["Cem"])
        rows = self.client.get(URL, {"include": "qualifications"}).data["results"]
        cem = {row["name"]: row for row in rows[2]["qualifications"]}
        self.assertEqual((cem["Truppmann"]["via"], cem["Truppmann"]["held"]), ("Truppführer", False))
        self.assertEqual((cem["Truppführer"]["via"], cem["Truppführer"]["held"]), (None, True))
        self.assertEqual(cem["Erste Hilfe"]["state"], "expired")

    def test_a_renewal_replaces_the_expired_record(self):
        self.qualify()
        Qualification.objects.create(
            type=self.aid, member=self.cem, date_acquired=self.today, date_expires=self.today + timedelta(days=700)
        )
        self.assertEqual(self.by_qualification(self.aid, "expired"), [])
        rows = self.client.get(URL, {"include": "qualifications"}).data["results"]
        self.assertEqual({row["name"]: row["state"] for row in rows[2]["qualifications"]}["Erste Hilfe"], "valid")

    def test_qualifications_need_their_own_right_per_department(self):
        self.qualify()
        self.staff(a=["qualifications.view_qualification"], b=[])
        # "Missing" must not claim anything about members whose qualifications stay hidden.
        self.assertEqual(self.by_qualification(self.lead, "missing"), ["Anna", "Ben"])
        rows = {row["name"]: row for row in self.client.get(URL, {"include": "qualifications"}).data["results"]}
        self.assertEqual(len(rows["Anna"]["qualifications"]), 2)
        self.assertIsNone(rows["Cem"]["qualifications"])

    def test_optional_fields_travel_only_on_request(self):
        row = self.client.get(URL).data["results"][0]
        for field in ("qualifications", "extra_fields", "canSwimm"):
            self.assertNotIn(field, row)

    def test_query_count_does_not_grow_with_members_for_qualifications(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        self.qualify()

        def queries():
            with CaptureQueriesContext(
                connection,
            ) as captured:
                self.client.get(URL, {"include": "qualifications"})
            return sum('FROM "qualifications_qualification"' in query["sql"] for query in captured)

        before = queries()
        for index in range(5):
            self.member(f"Neu{index}", self.a)
        self.assertEqual(queries(), before)

    # Additional fields

    def extras(self):
        def field(key, kind, department=None, options=()):
            MemberFieldDefinition.objects.create(
                key=key, label=key.title(), field_type=kind, department=department, options=list(options)
            )

        field("shirt", "select", options=["M, lang", "L"])
        field("groesse", "number")
        field("foto", "checkbox")
        field("kurs", "date")
        field("contains", "text")  # also the name of a database lookup
        field("intern", "text", department=self.b)
        values = {"shirt": "M, lang", "groesse": 9, "foto": True, "kurs": "2024-05-01", "contains": "Realschule"}
        Member.objects.filter(pk=self.anna.pk).update(extra_fields=values)
        Member.objects.filter(pk=self.ben.pk).update(extra_fields={"shirt": "L", "groesse": 10.5, "foto": False})
        Member.objects.filter(pk=self.cem.pk).update(extra_fields={"intern": "geheim", "groesse": 100})

    def test_additional_field_filters_follow_the_field_type(self):
        self.extras()
        self.assertEqual(self.names(extra__shirt='["M, lang"]'), ["Anna"])
        self.assertEqual(self.names(extra__shirt='["M, lang", "L"]'), ["Anna", "Ben"])
        self.assertEqual(self.names(extra__groesse__min="10"), ["Ben", "Cem"])
        self.assertEqual(self.names(extra__groesse__max="10,5"), ["Anna", "Ben"])
        self.assertEqual(self.names(extra__foto="true"), ["Anna"])
        self.assertEqual(self.names(extra__foto="false"), ["Ben", "Cem", "Dana"])
        self.assertEqual(self.names(extra__kurs__min="2024-05-01"), ["Anna"])
        self.assertEqual(self.names(extra__kurs__min="2024-05-02"), [])
        self.assertEqual(self.names(extra__contains="real"), ["Anna"])
        self.assertEqual(self.names(extra__contains__set="false"), ["Ben", "Cem", "Dana"])
        self.assertEqual(self.names(extra__shirt='["L"]', extra__groesse__min="10"), ["Ben"])

    def test_numbers_sort_as_numbers(self):
        self.extras()
        self.assertEqual(self.names(ordering="extra.groesse"), ["Anna", "Ben", "Cem", "Dana"])
        self.assertEqual(self.names(ordering="-extra.groesse"), ["Cem", "Ben", "Anna", "Dana"])

    def test_additional_fields_of_other_departments_stay_hidden(self):
        self.extras()
        self.cem.departments.add(self.a)
        self.staff(a=[])
        self.assertEqual(self.status_code(extra__intern="geheim"), 400)
        self.assertEqual(self.names(ordering="extra.intern"), ["Anna", "Ben", "Cem"])
        rows = self.client.get(URL, {"include": "extra_fields"}).data["results"]
        self.assertEqual(rows[2]["extra_fields"], {"groesse": 100})

    # Export

    def export(self, **params):
        params = {key.replace("__", "."): value for key, value in params.items()}
        response = self.client.get(f"{URL}export-excel/", params)
        self.assertEqual(response.status_code, 200)
        return [list(row) for row in load_workbook(BytesIO(response.content)).active.values]

    def test_export_follows_filters_order_and_dynamic_columns(self):
        self.qualify()
        self.extras()
        rows = self.export(
            columns=f"name,age,qualification.{self.aid.pk},qualifications,extra.foto,extra.groesse",
            age__min="12",
            ordering="-age",
        )
        self.assertEqual(rows[0], ["Vorname", "Alter", "Erste Hilfe", "Qualifikationen", "Foto", "Groesse"])
        self.assertEqual([row[0] for row in rows[1:]], ["Cem", "Anna", "Ben"])
        self.assertTrue(rows[1][2].startswith("Nein (abgelaufen am "))
        self.assertTrue(rows[2][2].startswith("Ja (bis "))
        self.assertIn("Truppmann", rows[2][3])
        self.assertEqual(rows[2][4:], ["Ja", 9])

    def test_export_leaves_qualifications_empty_without_the_right(self):
        self.qualify()
        self.staff(a=["members.export_member"])
        rows = self.export(columns=f"name,qualification.{self.aid.pk},qualifications")
        self.assertEqual(rows[1:], [["Anna", None, None], ["Ben", None, None]])
