"""Adressbuch: Pflege, Rechte, Abgleich mit MPF (ADR_STAMM/LIF_STAMM/PAR_ORT) und Verknüpfung mit Geräten."""

from datetime import date

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from rest_framework.test import APIClient

from contacts.models import Contact, Place
from equipment.models import Asset, AssetInspection, EquipmentGroup
from external_sync.models import SyncBinding, SyncJob, SyncOutboxEvent
from external_sync.mpf.apply import _bind
from external_sync.mpf.contacts import apply_contacts, apply_places, delete_contact, serialize_contact
from external_sync.mpf.equipment import apply_assets, apply_inspections, serialize_asset

User = get_user_model()
URL = "/api/v1/contacts/"


def user_with(*codenames):
    user = User.objects.create_user(f"u{User.objects.count()}", "u@example.org", "x")
    for codename in codenames:
        user.user_permissions.add(Permission.objects.get(content_type__app_label="contacts", codename=codename))
    return user


class ContactApiTests(TestCase):
    def setUp(self):
        self.client = APIClient(SERVER_NAME="localhost")
        self.maker = Contact.objects.create(company="Dräger", city="Lübeck", categories=["Hersteller"])
        self.shop = Contact.objects.create(company="Feuerwehrbedarf Süd", is_supplier=True, postal_code="69469")

    def test_permissions(self):
        self.client.force_authenticate(user_with())
        self.assertEqual(self.client.get(URL).status_code, 403)
        self.client.force_authenticate(user_with("view_contact"))
        self.assertEqual(self.client.get(URL).status_code, 200)
        self.assertEqual(self.client.post(URL, {"company": "X"}, format="json").status_code, 403)
        # Orte sind für alle angemeldeten lesbar (Vorschlag in Adressformularen), pflegen nur mit Recht
        Place.objects.create(postal_code="69514", city="Laudenbach")
        self.assertEqual(len(self.client.get(f"{URL}places/", {"q": "695"}).json()), 1)
        self.assertEqual(self.client.post(f"{URL}places/", {"city": "Y"}, format="json").status_code, 403)

    def test_create_with_people_search_and_filters(self):
        self.client.force_authenticate(user_with("view_contact", "add_contact", "change_contact", "delete_contact"))
        response = self.client.post(
            URL,
            {
                "company": "Prüfdienst Nord",
                "city": "Weinheim",
                "categories": ["Prüfstelle", "prüfstelle", " "],
                "iban": "de12 3456",
                "people": [{"first_name": "Eva", "last_name": "Muster", "function": "Disposition"}],
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertEqual((data["categories"], data["iban"], len(data["people"])), (["Prüfstelle"], "DE123456", 1))
        found = self.client.get(URL, {"q": "muster"}).json()  # Suche auch über Ansprechpersonen
        self.assertEqual([c["display_name"] for c in found], ["Prüfdienst Nord"])
        self.assertEqual([c["id"] for c in self.client.get(URL, {"kind": "supplier"}).json()], [self.shop.pk])
        self.assertEqual(self.client.post(URL, {"city": "Nur Ort"}, format="json").status_code, 400)
        people = [
            {"id": data["people"][0]["id"], "first_name": "Eva", "last_name": "Muster-Neu"},
            {"last_name": "Zweit"},
        ]
        updated = self.client.patch(f"{URL}{data['id']}/", {"people": people}, format="json").json()
        self.assertEqual([p["last_name"] for p in updated["people"]], ["Muster-Neu", "Zweit"])
        categories = self.client.get(f"{URL}categories/").json()
        self.assertIn({"name": "Hersteller", "count": 1}, categories)

    def test_linked_contact_is_archived_not_deleted(self):
        self.client.force_authenticate(user_with("view_contact", "delete_contact", "change_contact"))
        Asset.objects.create(group=EquipmentGroup.objects.get(code="GAS"), name="PA", manufacturer_contact=self.maker)
        self.assertEqual(self.client.delete(f"{URL}{self.maker.pk}/").status_code, 400)
        self.client.post(f"{URL}{self.maker.pk}/archive/", {}, format="json")
        self.assertEqual([c["id"] for c in self.client.get(URL).json()], [self.shop.pk])
        self.assertEqual([c["id"] for c in self.client.get(URL, {"archived": "1"}).json()], [self.maker.pk])
        links = self.client.get(f"{URL}{self.maker.pk}/links/").json()
        self.assertEqual(links["manufactured"][0]["name"], "PA")


class ContactSyncTests(TestCase):
    def setUp(self):
        self.job = SyncJob.objects.create(name="MPF", provider=SyncJob.Provider.MPF)

    def test_apply_update_delete(self):
        result = apply_contacts(
            self.job,
            [
                {
                    "external_id": "ADR_STAMM:A1",
                    "fields": {
                        "company": "Dolezych",
                        "city": "Dortmund",
                        "categories": ["Lieferant"],
                        "usage": ["Hersteller (Geräte)"],
                        "people": [{"last_name": "Muster", "phone": "0231 1"}],
                    },
                },
                {"external_id": "LIF_STAMM:L1", "fields": {"company": "Lentner", "discount": "5", "iban": "DE00"}},
            ],
        )
        self.assertEqual([r["status"] for r in result["results"]], ["created", "created"])
        maker = Contact.objects.get(company="Dolezych")
        self.assertEqual(
            (maker.is_supplier, maker.usage, maker.people.get().phone), (False, ["Hersteller (Geräte)"], "0231 1")
        )
        self.assertTrue(Contact.objects.get(company="Lentner").is_supplier)
        apply_contacts(
            self.job, [{"external_id": "ADR_STAMM:A1", "fields": {"company": "Dolezych GmbH", "people": []}}]
        )
        maker.refresh_from_db()
        self.assertEqual((maker.company, maker.people.count()), ("Dolezych GmbH", 0))
        # Verknüpft mit einem Gerät: MPF-Löschung archiviert nur
        Asset.objects.create(group=EquipmentGroup.objects.get(code="GSO"), name="Kette", manufacturer_contact=maker)
        self.assertEqual(delete_contact(self.job, "ADR_STAMM:A1")["status"], "archived")
        maker.refresh_from_db()
        self.assertIsNotNone(maker.archived_at)
        self.assertEqual(delete_contact(self.job, "LIF_STAMM:L1")["status"], "deleted")

    def test_outbox_and_serialize(self):
        with self.captureOnCommitCallbacks(execute=True):
            contact = Contact.objects.create(company="Neu GmbH", is_supplier=True, archived_at=date(2026, 1, 2))
        event = SyncOutboxEvent.objects.get(object_type=SyncBinding.ObjectType.CONTACT)
        self.assertEqual(event.payload["fields"]["company"], "Neu GmbH")
        self.assertTrue(event.payload["fields"]["is_supplier"])
        self.assertEqual(serialize_contact(contact, self.job)["fields"]["archived_at"], "2026-01-02")
        with self.captureOnCommitCallbacks(execute=True):
            contact.people.create(last_name="Muster")  # Ansprechperson → Adresse geändert
        self.assertEqual(SyncOutboxEvent.objects.filter(object_type=SyncBinding.ObjectType.CONTACT).count(), 2)

    def test_places(self):
        Place.objects.create(
            postal_code="69514", city="Laudenbach"
        )  # schon im JF Manager: wird verknüpft, nicht doppelt
        result = apply_places(
            self.job,
            [
                {
                    "external_id": "PAR_ORT:1",
                    "fields": {"postal_code": "69514", "city": "Laudenbach", "dialing_code": "06201"},
                },
                {"external_id": "PAR_ORT:2", "fields": {"postal_code": "69469", "city": "Weinheim"}},
                {"external_id": "PAR_ORT:3", "fields": {"city": ""}},
            ],
        )
        self.assertEqual([r["status"] for r in result["results"]], ["updated", "created", "error"])
        self.assertEqual(Place.objects.get(city="Laudenbach").dialing_code, "06201")

    def test_equipment_links(self):
        apply_contacts(self.job, [{"external_id": "ADR_STAMM:A1", "fields": {"company": "Dräger"}}])
        apply_contacts(self.job, [{"external_id": "LIF_STAMM:L1", "fields": {"company": "Lentner"}}])
        maker = Contact.objects.get(company="Dräger")
        result = apply_assets(
            self.job,
            [
                {
                    "external_id": "GAS_STAMM:G1",
                    "group": "GAS",
                    "fields": {"name": "PA"},
                    "manufacturer_contact_external_id": "ADR_STAMM:A1",
                    "supplier_contact_external_id": "LIF_STAMM:L1",
                }
            ],
        )
        self.assertEqual(result["results"][0]["status"], "created", result)
        asset = Asset.objects.get(name="PA")
        self.assertEqual((asset.manufacturer_contact, asset.supplier_contact.company), (maker, "Lentner"))
        fields = serialize_asset(asset, self.job)["fields"]
        self.assertEqual(fields["manufacturer_contact_external_id"], "ADR_STAMM:A1")
        apply_inspections(
            self.job,
            [
                {
                    "external_id": "GAS_PRUEF:P1",
                    "asset_external_id": "GAS_STAMM:G1",
                    "place_contact_external_id": "ADR_STAMM:A1",
                    "fields": {"date": "2026-05-01", "result": "passed", "place": "Dräger"},
                }
            ],
        )
        self.assertEqual(AssetInspection.objects.get().place_contact, maker)

    def test_job_bind(self):
        contact = Contact.objects.create(company="X")
        _bind(self.job, SyncBinding.ObjectType.CONTACT, "ADR_STAMM:X", contact)
        self.assertEqual(self.job.bindings.get(object_type="contact").object_id, contact.pk)
