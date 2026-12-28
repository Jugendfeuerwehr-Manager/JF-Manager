"""Driving licence at the crew plan: one answer per person, and "unknown" is not "no"."""

from datetime import timedelta

from django.utils import timezone

from operations.tests.base import OperationTestCase
from qualifications.licences import classes
from qualifications.models import Qualification, QualificationType


class LicenceTests(OperationTestCase):
    def setUp(self):
        super().setUp()
        self.client = self.client_for("fahrzeug", "view_operation", "write_vehicle_report")
        self.hlf.details = {"licence": "Klasse C"}
        self.hlf.save()
        self.day = timezone.localdate()

    def may_drive(self, vehicle=True):
        params = {"vehicle": self.line.pk} if vehicle else {}
        data = self.client.get(f"{self.url}crew-candidates/", params).json()
        return {row["name"].split()[0]: row["may_drive"] for row in data["results"]}

    def licence(self, member, until, **extra):
        kind = QualificationType.objects.create(name="Führerschein CE", licence_classes="C, CE", expires=True, **extra)
        Qualification.objects.create(
            type=kind,
            member=member,
            date_acquired=self.day - timedelta(days=900),
            date_expires=self.day + timedelta(days=until),
        )
        return kind

    def test_classes_are_read_from_free_text(self):
        self.assertEqual(classes("Klasse C / c1e"), {"C", "C1E"})
        self.assertEqual(classes("kein"), set())

    def test_unknown_without_vehicle_class_or_types(self):
        self.assertEqual(set(self.may_drive().values()), {None})
        self.licence(self.anna, 100)
        self.assertEqual(set(self.may_drive(vehicle=False).values()), {None})
        self.hlf.details = {}
        self.hlf.save()
        self.assertEqual(set(self.may_drive().values()), {None})

    def test_valid_evidence_counts_and_expired_does_not(self):
        kind = self.licence(self.anna, 100)
        self.assertEqual(self.may_drive(), {"Anna": True, "Ben": False})
        Qualification.objects.filter(type=kind).update(date_expires=self.day - timedelta(days=1))
        self.assertEqual(self.may_drive(), {"Anna": False, "Ben": False})

    def test_medical_evidence_is_never_used(self):
        self.licence(self.anna, 100, is_medical=True)
        self.assertEqual(set(self.may_drive().values()), {None})

    def test_vehicle_of_another_operation_is_unknown(self):
        self.assertEqual(self.client.get(f"{self.url}crew-candidates/", {"vehicle": 99999}).status_code, 404)
