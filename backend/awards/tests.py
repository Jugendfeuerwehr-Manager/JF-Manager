"""Ehrungen und Beförderungen: Regelauswertung, Vorschlagsliste, Eintragen, Regeln aus MPF."""

from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from awards.engine import full_years, proposals
from awards.models import AwardRule
from departments.models import Department
from external_sync.models import SyncJob
from external_sync.mpf.awards import apply_award_rules
from members.models import Event, EventType, Group, Member
from qualifications.models import Qualification, QualificationType

User = get_user_model()


def member(dept, **kwargs):
    group = kwargs.pop("group", None)
    m = Member.objects.create(name=kwargs.pop("name", "Max"), lastname="M", **kwargs)
    m.departments.add(dept)
    if group:
        m.groups.add(group)
    return m


def loaded(qs):
    return qs.prefetch_related("event_set__type", "qualifications__type", "departments", "groups")


class EngineTests(TestCase):
    def setUp(self):
        self.dept = Department.objects.create(name="Einsatz", code="ea", kind="einsatz")
        self.active = Group.objects.create(name="Aktive", department=self.dept)
        self.band = Group.objects.create(name="Spielmannszug", department=self.dept)
        self.bronze = AwardRule.objects.create(
            kind="honour", name="Ehrennadel Bronze", years_of_service=10, service_from_age=10
        )
        self.gold = AwardRule.objects.create(
            kind="honour",
            name="Ehrenzeichen Gold",
            years_of_service=40,
            conditions=[
                {"type": "require", "category": "Ehrung", "value": "Ehrennadel Bronze"},
                {"type": "exclude", "category": "Einheit", "value": "Spielmannszug"},
            ],
        )
        self.fm = AwardRule.objects.create(
            kind="promotion", name="Feuerwehrmann", previous_rank="Anwärter", min_age=18, course_count=1
        )
        self.ref = date(2026, 12, 31)

    def run_for(self, *members):
        return {
            (p.member.pk, p.rule.name): p
            for p in proposals(
                loaded(Member.objects.filter(pk__in=[m.pk for m in members])), list(AwardRule.objects.all()), self.ref
            )
        }

    def test_years_and_age_counting(self):
        self.assertEqual(full_years(date(2016, 12, 31), self.ref), 10)
        self.assertEqual(full_years(date(2017, 1, 1), self.ref), 9)
        # Dienstzeit zählt erst ab 10 Jahren: Eintritt mit 8 zählt ab dem 10. Geburtstag
        young = member(
            self.dept, joined=date(2014, 1, 1), birthday=date(2007, 6, 1), group=self.active
        )  # zählt ab 06/2017
        result = self.run_for(young)
        self.assertEqual(result[(young.pk, "Ehrennadel Bronze")].status, "next_year")

    def test_honour_conditions_and_already_awarded(self):
        veteran = member(self.dept, joined=date(1980, 1, 1), birthday=date(1960, 1, 1), group=self.active)
        band = member(self.dept, name="Band", joined=date(1980, 1, 1), birthday=date(1960, 1, 1), group=self.band)
        result = self.run_for(veteran, band)
        self.assertEqual(result[(veteran.pk, "Ehrennadel Bronze")].status, "due")
        self.assertEqual(result[(veteran.pk, "Ehrenzeichen Gold")].status, "open")  # Bronze fehlt noch
        honour = EventType.objects.create(name="Ehrung")
        for m in (veteran, band):
            Event.objects.create(member=m, type=honour, title="Ehrennadel Bronze", datetime=date(1990, 1, 1))
        result = self.run_for(veteran, band)
        self.assertNotIn((veteran.pk, "Ehrennadel Bronze"), result)
        self.assertEqual(result[(veteran.pk, "Ehrenzeichen Gold")].status, "due")
        self.assertEqual(result[(band.pk, "Ehrenzeichen Gold")].status, "open")  # Ausnahme Spielmannszug

    def test_promotion(self):
        candidate = member(self.dept, rank="Anwärter", birthday=date(2008, 3, 1))
        other = member(self.dept, name="Other", rank="Oberlöschmeister", birthday=date(1990, 1, 1))
        result = self.run_for(candidate, other)
        self.assertNotIn((other.pk, "Feuerwehrmann"), result)  # anderer Dienstgrad
        self.assertEqual(result[(candidate.pk, "Feuerwehrmann")].status, "open")  # Lehrgang fehlt
        course = QualificationType.objects.create(name="Truppmann Teil 1", category="course")
        Qualification.objects.create(type=course, member=candidate, date_acquired=date(2025, 5, 1))
        self.assertEqual(self.run_for(candidate)[(candidate.pk, "Feuerwehrmann")].status, "due")


class ApiTests(TestCase):
    def setUp(self):
        self.dept = Department.objects.create(name="Einsatz", code="ea", kind="einsatz")
        self.rule = AwardRule.objects.create(kind="promotion", name="Feuerwehrmann", previous_rank="Anwärter")
        self.candidate = member(self.dept, rank="Anwärter")
        rank = EventType.objects.create(name="Dienstgrad")
        self.old_rank = Event.objects.create(
            member=self.candidate, type=rank, title="Anwärter", datetime=date(2024, 1, 1)
        )
        self.client = APIClient(SERVER_NAME="localhost")
        self.client.force_authenticate(User.objects.create_superuser("root", "r@example.org", "x"))

    def test_proposals_and_grant_promotion(self):
        data = self.client.get("/api/v1/awards/proposals/", {"year": 2026}).json()
        self.assertEqual([(r["member"]["id"], r["status"]) for r in data["results"]], [(self.candidate.pk, "due")])
        response = self.client.post(
            "/api/v1/awards/proposals/grant/",
            {"member": self.candidate.pk, "rule": self.rule.pk, "date": "2026-05-01"},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        self.candidate.refresh_from_db()
        self.old_rank.refresh_from_db()
        self.assertEqual((self.candidate.rank, self.old_rank.end_date), ("Feuerwehrmann", date(2026, 5, 1)))
        self.assertTrue(
            Event.objects.filter(member=self.candidate, type__name="Dienstgrad", title="Feuerwehrmann").exists()
        )
        self.assertEqual(self.client.get("/api/v1/awards/proposals/", {"year": 2026}).json()["results"], [])

    def test_no_access_without_rights(self):
        self.client.force_authenticate(User.objects.create_user("plain", "p@example.org", "x"))
        self.assertEqual(self.client.get("/api/v1/awards/proposals/").status_code, 403)
        self.assertEqual(self.client.get("/api/v1/awards/rules/").status_code, 403)

    def test_rules_from_mpf_are_read_only_and_replaced(self):
        job = SyncJob.objects.create(name="MPF", provider=SyncJob.Provider.MPF)
        result = apply_award_rules(
            job,
            [
                {
                    "external_id": "PAR_EHR:1",
                    "kind": "honour",
                    "name": "Ehrennadel Bronze Kfv",
                    "years_of_service": 10,
                    "service_from_age": 10,
                },
                {
                    "external_id": "PAR_BEFOERD:2",
                    "kind": "promotion",
                    "name": "Feuerwehrfrau",
                    "gender": "female",
                    "previous_rank": "Anwärterin",
                    "min_age": 18,
                    "conditions": [
                        {"type": "exclude", "category": "Einheit", "value": "Altersmannschaft"},
                        {"type": "x"},
                    ],
                },
            ],
        )
        self.assertEqual(result["created"], 2)
        mpf_rule = AwardRule.objects.get(external_id="PAR_BEFOERD:2")
        self.assertEqual((mpf_rule.gender, len(mpf_rule.conditions)), ("female", 1))
        from external_sync.models import SyncOutboxEvent

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.patch(f"/api/v1/awards/rules/{mpf_rule.pk}/", {"min_age": 17}, format="json")
        self.assertEqual(response.status_code, 200, response.content)  # auch MPF-Regeln pflegbar → zurück nach MPF
        event = SyncOutboxEvent.objects.get(object_type="award_rule")
        self.assertEqual((event.external_id, event.payload["fields"]["min_age"]), ("PAR_BEFOERD:2", 17))
        kind_change = self.client.patch(f"/api/v1/awards/rules/{mpf_rule.pk}/", {"kind": "honour"}, format="json")
        self.assertEqual(kind_change.status_code, 400)
        from external_sync.mpf.awards import rule_bound

        self.assertEqual(rule_bound(job, {"jfm_id": self.rule.pk, "external_id": "PAR_BEFOERD:NEU"})["status"], "bound")
        self.rule.refresh_from_db()
        self.assertEqual(self.rule.external_id, "PAR_BEFOERD:NEU")
        self.rule.external_id = ""
        self.rule.save()
        apply_award_rules(job, [{"external_id": "PAR_EHR:1", "kind": "honour", "name": "Ehrennadel Bronze Kfv"}])
        self.assertFalse(AwardRule.objects.filter(external_id="PAR_BEFOERD:2").exists())
        self.assertTrue(AwardRule.objects.filter(pk=self.rule.pk).exists())  # eigene Regel bleibt
