"""Artikel und Bestandsbaum."""

from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from equipment.models import Article, Asset, AssetInspection, EquipmentGroup, InspectionType
from equipment.services import recompute
from external_sync.models import SyncOutboxEvent
from inventory.models import StorageLocation

User = get_user_model()
URL = "/api/v1/equipment/"


class ArticleTests(TestCase):
    def setUp(self):
        self.gas = EquipmentGroup.objects.get(code="GAS")
        self.fzg = EquipmentGroup.objects.get(code="FZG")
        self.hlf = Asset.objects.create(group=self.fzg, name="HLF 20")
        mk = lambda **kw: Asset.objects.create(group=self.gas, **kw)  # noqa: E731
        self.f1 = mk(name="Atemluftflasche", model="6 l 300 bar", manufacturer="Dräger", size="CFK", number="1")
        self.f2 = mk(
            name="Atemluftflasche",
            model="6 l 300 bar",
            manufacturer="Dräger",
            size="Stahl",
            number="2",
            vehicle=self.hlf,
            compartment="G1",
        )
        self.f3 = mk(
            name="Atemluftflasche",
            model="6 l 300 bar",
            manufacturer="Dräger",
            size="CFK",
            number="3",
            location="Flaschenlager",
        )
        self.mask = mk(name="Vollmaske", model="FPS 7000", number="4")
        itype = InspectionType.objects.create(
            group=self.gas, code="FLA", name="Flaschenprüfung", interval_value=5, interval_unit="year"
        )
        AssetInspection.objects.create(
            asset=self.f1, type=itype, code="FLA", date=date.today() - timedelta(days=2), result="planned"
        )
        recompute([self.f1.pk])
        StorageLocation.objects.create(name="Flaschenlager")
        self.admin = User.objects.create_superuser("root", "r@example.org", "x")
        self.client = APIClient(SERVER_NAME="localhost")
        self.client.force_authenticate(self.admin)

    def test_suggest_and_adopt_articles_from_stock(self):
        items = self.client.get(f"{URL}articles/suggestions/").json()["items"]
        flasks = next(i for i in items if i["name"] == "Atemluftflasche")
        self.assertEqual((flasks["count"], flasks["sizes"]), (3, ["CFK", "Stahl"]))
        result = self.client.post(f"{URL}articles/adopt/", {"keys": [flasks["key"]]}, format="json").json()
        self.assertEqual(result, {"created": 1, "linked": 3})
        article = Article.objects.get(name="Atemluftflasche")
        self.assertEqual(article.assets.count(), 3)
        self.assertIsNone(Asset.objects.get(pk=self.mask.pk).article)
        # Erneut übernehmen legt nichts doppelt an
        self.assertEqual(
            self.client.post(f"{URL}articles/adopt/", {}, format="json").json()["created"], 1
        )  # nur Vollmaske

    def test_editing_article_writes_shared_fields_into_every_piece(self):
        article = Article.objects.create(
            group=self.gas, name="Atemluftflasche", model="6 l 300 bar", manufacturer="Dräger"
        )
        Asset.objects.filter(pk__in=[self.f1.pk, self.f2.pk]).update(article=article)
        SyncOutboxEvent.objects.all().delete()
        response = self.client.patch(f"{URL}articles/{article.pk}/", {"manufacturer": "Luxfer"}, format="json")
        self.assertEqual(response.status_code, 200, response.json())
        self.assertEqual(response.json()["updated_assets"], 2)
        self.assertEqual(set(Asset.objects.filter(article=article).values_list("manufacturer", flat=True)), {"Luxfer"})
        self.assertEqual(Asset.objects.get(pk=self.f3.pk).manufacturer, "Dräger")  # nicht im Artikel

    def test_new_piece_from_article_takes_base_data(self):
        article = Article.objects.create(
            group=self.gas, name="ABEK-Filter", model="940", manufacturer="Dräger", category="Filter"
        )
        response = self.client.post(
            f"{URL}assets/", {"article": article.pk, "number": "F-1", "size": ""}, format="json"
        )
        self.assertEqual(response.status_code, 201, response.json())
        asset = Asset.objects.get(number="F-1")
        self.assertEqual(
            (asset.group, asset.name, asset.model, asset.category, asset.article),
            (self.gas, "ABEK-Filter", "940", "Filter", article),
        )
        other = Article.objects.create(group=self.fzg, name="Fahrzeug")
        self.assertEqual(
            self.client.patch(f"{URL}assets/{asset.pk}/", {"article": other.pk}, format="json").status_code, 400
        )

    def test_assign_and_delete_keeps_pieces(self):
        article = Article.objects.create(group=self.gas, name="Vollmaske FPS", model="FPS 7000")
        self.assertEqual(
            self.client.post(
                f"{URL}articles/{article.pk}/assign/", {"assets": [self.mask.pk, self.hlf.pk]}, format="json"
            ).json()["done"],
            1,
        )
        self.mask.refresh_from_db()
        self.assertEqual((self.mask.article, self.mask.name), (article, "Vollmaske FPS"))
        self.client.delete(f"{URL}articles/{article.pk}/")
        self.mask.refresh_from_db()
        self.assertIsNone(self.mask.article)
        self.assertEqual(self.mask.name, "Vollmaske FPS")

    def test_tree_by_article_room_and_vehicle_with_filters(self):
        article = Article.objects.create(group=self.gas, name="Atemluftflasche", model="6 l 300 bar")
        Asset.objects.filter(name="Atemluftflasche").update(article=article)
        tree = self.client.get(f"{URL}assets/tree/").json()
        gas = next(g for g in tree if g["filter"] == {"group": "GAS"})
        self.assertEqual((gas["count"], gas["due"], gas["overdue"]), (4, 1, 1))
        node = next(c for c in gas["children"] if c["kind"] == "article")
        self.assertEqual([s["label"] for s in node["children"]], ["CFK", "Stahl"])
        cfk = node["children"][0]
        listed = self.client.get(f"{URL}assets/", cfk["filter"]).json()
        self.assertEqual(listed["count"], 2)
        loose = next(c for c in gas["children"] if c["kind"] == "name")
        self.assertEqual(self.client.get(f"{URL}assets/", loose["filter"]).json()["count"], 1)

        rooms = self.client.get(f"{URL}assets/tree/", {"mode": "room"}).json()
        self.assertEqual(rooms[0]["label"], "Flaschenlager")
        self.assertEqual(self.client.get(f"{URL}assets/", rooms[0]["filter"]).json()["count"], 1)
        vehicles = self.client.get(f"{URL}assets/tree/", {"mode": "vehicle"}).json()
        comp = vehicles[0]["children"][0]
        self.assertEqual((comp["label"], comp["count"]), ("Geräteraum G1", 1))
        self.assertEqual(self.client.get(f"{URL}assets/", comp["filter"]).json()["count"], 1)


class ArticleDocumentTests(TestCase):
    """Bild und Dokumente am Artikel (nur JF Manager, kein Abgleich mit MPF)."""

    @property
    def PNG(self):  # noqa: N802
        import io

        from PIL import Image

        buffer = io.BytesIO()
        Image.new("RGB", (8, 8), "red").save(buffer, format="PNG")
        return buffer.getvalue()

    def setUp(self):
        import tempfile

        from django.test import override_settings

        self._media = override_settings(MEDIA_ROOT=tempfile.mkdtemp(prefix="jf-article-docs-"))
        self._media.enable()
        self.addCleanup(self._media.disable)
        self.article = Article.objects.create(group=EquipmentGroup.objects.get(code="GAS"), name="Atemluftflasche")
        self.client = APIClient(SERVER_NAME="localhost")
        self.client.force_authenticate(User.objects.create_superuser("root", "r@example.org", "x"))

    def _upload(self, name, content, **extra):
        from django.core.files.uploadedfile import SimpleUploadedFile

        upload = SimpleUploadedFile(name, content)
        return self.client.post(
            f"{URL}articles/{self.article.pk}/attachments/", {"file": upload, **extra}, format="multipart"
        )

    def test_upload_image_and_document_then_remove(self):
        SyncOutboxEvent.objects.all().delete()
        with self.captureOnCommitCallbacks(execute=True):
            image = self._upload("foto.png", self.PNG, as_image="1")
            sheet = self._upload("datenblatt.pdf", b"%PDF-1.4\n%%EOF\n")
        self.assertEqual(image.status_code, 201, image.content)
        image_id = image.json()["created"][0]
        self.assertEqual(self.client.get(f"{URL}articles/{self.article.pk}/").json()["image_id"], image_id)
        self.assertEqual(len(self.client.get(f"{URL}articles/{self.article.pk}/attachments/").json()), 2)
        self.assertFalse(SyncOutboxEvent.objects.exists())  # Artikel gibt es in MPF nicht
        # Ein PDF ist kein Artikelbild
        pdf_id = sheet.json()["created"][0]
        self.assertEqual(
            self.client.post(f"{URL}articles/{self.article.pk}/image/", {"attachment": pdf_id}).status_code, 400
        )
        # Versionen über die allgemeine Anhang-API
        self.assertTrue(self.client.get(f"/api/v1/attachments/{pdf_id}/versions/").json()["may_change"])
        # Bild entfernen löst die Verknüpfung
        self.client.delete(f"{URL}articles/{self.article.pk}/attachments/{image_id}/")
        self.article.refresh_from_db()
        self.assertIsNone(self.article.image_id)

    def test_viewer_without_manage_right_cannot_upload(self):
        from django.contrib.auth.models import Group, Permission

        from departments.models import Department, UserDepartmentRole

        viewer = User.objects.create_user("v", password="x")
        role = Group.objects.create(name="sehen")
        role.permissions.set(Permission.objects.filter(content_type__app_label="equipment", codename="view_asset"))
        UserDepartmentRole.objects.create(user=viewer, department=Department.objects.create(name="E", code="e")).groups.add(role)
        self.client.force_authenticate(viewer)
        self.assertEqual(self.client.get(f"{URL}articles/{self.article.pk}/attachments/").status_code, 200)
        self.assertEqual(self._upload("x.pdf", b"%PDF-1.4\n%%EOF\n").status_code, 403)
