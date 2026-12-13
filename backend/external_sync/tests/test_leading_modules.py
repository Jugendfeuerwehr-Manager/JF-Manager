"""Ablösung (Phase J): führende Module festlegen, Connector liest sie und meldet den Stand."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from external_sync.models import SyncJob
from external_sync.mpf.leading import clean_modules, leading_modules, report_applied


class LeadingModulesTests(TestCase):
    def setUp(self):
        self.job = SyncJob.objects.create(name="MPF", provider=SyncJob.Provider.MPF)
        self.client = APIClient(SERVER_NAME="localhost")
        self.client.force_authenticate(get_user_model().objects.create_superuser("root", "r@example.org", "x"))

    def test_clean_only_known_modules(self):
        self.assertEqual(clean_modules(["kld", "ADR", "BEN", "x", "KLD"]), ["ADR", "KLD"])
        self.assertEqual(clean_modules("KLD"), [])

    def test_set_read_and_report(self):
        url = f"/api/v1/sync-jobs/{self.job.pk}/leading-modules/"
        response = self.client.post(url, {"modules": ["KLD", "BEN"]}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["modules"], ["KLD"])  # Benutzerverwaltung selbst ist kein Modul der Liste
        self.job.refresh_from_db()
        self.assertEqual(leading_modules(self.job), {"modules": ["KLD"]})
        report_applied(self.job, {"modules": {"KLD": {"rows": 12, "users": 3}}})
        data = self.client.get(url).json()
        self.assertEqual(data["applied"]["modules"]["KLD"], {"rows": 12, "users": 3})
        self.assertIn({"code": "GMP", "label": "Medizinprodukte"}, data["available"])
