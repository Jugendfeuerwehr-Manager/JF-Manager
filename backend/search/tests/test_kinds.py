"""Rules that belong to single data types; the general rights test covers all of them."""

import datetime

from django.contrib.auth.models import Group as Role
from django.contrib.auth.models import Permission
from django.utils import timezone
from dynamic_preferences.registries import global_preferences_registry

from contacts.models import Contact
from departments.models import UserDepartmentRole
from equipment.models import Asset, AssetSet, EquipmentGroup, GroupAccess
from members.models import Attachment, Group, MemberList
from operations.models import Operation
from orders.models import Order
from qualifications.models import Qualification, QualificationType, SpecialTask, SpecialTaskType
from servicebook.models import Service
from training.models import LibraryBlock, TrainingBlock, TrainingSession, TrainingTemplate, TrainingTemplateBlock

from .test_search import SearchTestCase


class KindTestCase(SearchTestCase):
    def service(self, topic, days=1, **fields):
        start = timezone.now() + datetime.timedelta(days=days)
        fields.setdefault("department", self.north)
        return Service.objects.create(topic=topic, start=start, end=start + datetime.timedelta(hours=2), **fields)

    def session(self, title, **fields):
        fields.setdefault("department", self.north)
        fields.setdefault("status", TrainingSession.Status.PUBLISHED)
        return TrainingSession.objects.create(
            title=title,
            date=timezone.localdate(),
            start_time=datetime.time(18),
            end_time=datetime.time(20),
            **fields,
        )

    def qualification(self, name="Sprechfunker", **person):
        kind, _ = QualificationType.objects.get_or_create(name=name)
        return Qualification.objects.create(type=kind, date_acquired=datetime.date(2025, 1, 1), **person)

    def everything(self, data):
        return self.titles(data) + self.other_titles(data)

    def preview(self, user, kind, record, status=200):
        return self.call(user, "preview/", status=status, kind=kind, id=record.pk, department=self.north.pk)

    def action_keys(self, user, kind, record):
        return [step["key"] for step in self.preview(user, kind, record)["actions"]]


class ServiceAndTrainingTests(KindTestCase):
    def test_next_date_first_then_the_latest_past(self):
        for days in (-30, -2, 20, 3):
            self.service(f"Knotenkunde {days}", days)
        self.assertEqual(
            self.titles(self.call(self.admin, query="knotenkunde", department=self.north.pk)),
            ["Knotenkunde 3", "Knotenkunde 20", "Knotenkunde -2", "Knotenkunde -30"],
        )

    def test_hidden_services_and_drafts_stay_hidden(self):
        user = self.staff(self.north, rights=("view_service", "view_trainingsession"))
        hidden = [self.service("Geheimabend", restricted=True), self.session("Geheimabend", restricted=True)]
        draft = self.session("Geheimabend", status=TrainingSession.Status.DRAFT)
        self.assertEqual(self.everything(self.call(user, query="geheimabend", department=self.north.pk)), [])
        for kind, record in (("service", hidden[0]), ("training_session", hidden[1]), ("training_session", draft)):
            self.preview(user, kind, record, status=404)
        self.assertEqual(len(self.titles(self.call(self.admin, query="geheimabend", department=self.north.pk))), 3)

    def test_incidents_are_neither_found_nor_shown(self):
        record = self.service("Knotenkunde", events="Schnittverletzung")
        self.assertEqual(self.everything(self.call(self.admin, query="schnittverletzung")), [])
        self.assertNotIn("Schnittverletzung", str(self.preview(self.admin, "service", record)))

    def test_linked_plan_is_offered_only_with_its_right(self):
        record = self.service("Knotenkunde", training_session=self.session("Knotenkunde"))
        self.assertEqual(self.action_keys(self.admin, "service", record), ["plan", "edit"])
        self.assertEqual(self.action_keys(self.staff(self.north, rights=("view_service",)), "service", record), [])

    def test_library_needs_the_training_module_and_editing_the_library_right(self):
        reader = self.staff(self.north, rights=("view_trainingsession",), name="reader")
        author = self.staff(self.north, rights=("view_trainingsession", "can_manage_library"), name="author")
        outsider = self.staff(self.north, name="outsider")
        own = LibraryBlock.objects.create(title="Mastwurf", created_by=author)
        other = LibraryBlock.objects.create(title="Mastwurf")
        self.assertEqual(len(self.titles(self.call(reader, query="mastwurf", department=self.north.pk))), 2)
        self.assertEqual(self.everything(self.call(outsider, query="mastwurf")), [])
        self.preview(outsider, "library_block", own, status=404)
        self.assertEqual(self.action_keys(author, "library_block", own), ["edit"])
        self.assertEqual(self.action_keys(author, "library_block", other), [])
        self.assertEqual(self.action_keys(reader, "library_block", own), [])


class PersonRecordTests(KindTestCase):
    def test_member_comes_before_records_about_the_member(self):
        self.qualification(member=self.lena)
        Order.objects.create(member=self.lena, department=self.north)
        data = self.call(self.admin, query="krueger lena", department=self.north.pk)
        self.assertEqual(data["groups"][0]["kind"], "member")
        self.assertEqual({group["kind"] for group in data["groups"]}, {"member", "qualification", "order"})

    def test_way_to_the_member_only_if_visible(self):
        order = Order.objects.create(member=self.jonas, department=self.north)
        user = self.staff(self.north, rights=("view_order", "view_member"))
        self.assertEqual(self.action_keys(user, "order", order), [])
        self.assertEqual(self.action_keys(self.admin, "order", order), ["member", "edit"])

    def test_own_records_open_only_with_organisation_scope(self):
        user = self.staff(self.north, rights=("view_qualification",))
        own = self.qualification(user=user)
        Attachment.objects.create(content_object=own, name="Sprechfunkerzeugnis")
        for department in (None, self.north.pk):
            self.assertEqual(self.everything(self.call(user, query="sprechfunker", department=department)), [])
        found = self.call(self.admin, query="sprechfunker", department=self.north.pk)["other_departments"]["results"]
        self.assertEqual({hit["kind"] for hit in found}, {"qualification", "attachment"})
        self.assertEqual({hit["open_in"]["id"] for hit in found}, {None})


class GroupTests(KindTestCase):
    def test_counts_only_visible_members(self):
        group = Group.objects.create(name="Wasserratten", department=self.north)
        for member in (self.lena, self.jonas):
            member.groups.add(group)
        facts = self.preview(self.admin, "group", group)["facts"]
        self.assertEqual(facts, [{"label": "Mitglieder", "value": "2"}])
        user = self.staff(self.north, rights=("view_group", "view_member"))
        self.assertEqual(self.preview(user, "group", group)["facts"], [{"label": "Mitglieder", "value": "1"}])
        without = self.staff(self.north, rights=("view_group",), name="groups")
        self.assertEqual(self.preview(without, "group", group)["facts"], [])


class AttachmentTests(KindTestCase):
    RIGHTS = {
        "member": ("view_member",),
        "member_list": ("view_memberlist",),
        "qualification": ("view_qualification",),
        "special_task": ("view_specialtask",),
        "training": ("view_trainingsession", "view_trainingblock"),
    }

    def setUp(self):
        super().setUp()
        session = self.session("Knotenkunde")
        task = SpecialTaskType.objects.create(name="Kleiderwart")
        library = LibraryBlock.objects.create(title="Mastwurf")
        owners = {
            "member": (self.lena, f"/members/{self.lena.pk}?tab=attachments"),
            "member_list": (MemberList.objects.create(name="Zeltlager", department=self.north), "/lists/{}"),
            "qualification": (self.qualification(member=self.lena), "/qualifications/{}"),
            "special_task": (
                SpecialTask.objects.create(task=task, member=self.lena, start_date=datetime.date(2025, 1, 1)),
                "/qualifications/specialtasks/{}",
            ),
            "training": (
                TrainingBlock.objects.create(session=session, title="Teil 1", duration_minutes=30),
                f"/training/sessions/{session.pk}/plan",
            ),
            "library": (library, "/training/library?block={}"),
        }
        self.targets = {}
        for name, (owner, target) in owners.items():
            Attachment.objects.create(content_object=owner, name=f"Beleg {name}")
            self.targets[f"Beleg {name}"] = target.format(owner.pk)

    def found(self, user):
        data = self.call(user, query="beleg", kind="attachment", department=self.north.pk)
        self.assertEqual(self.other_titles(data), [])
        return {result["title"]: result["to"] for group in data["groups"] for result in group["results"]}

    def test_each_file_leads_to_its_owner(self):
        self.assertEqual(self.found(self.admin), self.targets)

    def test_right_of_the_owner_decides(self):
        for name, rights in self.RIGHTS.items():
            user = self.staff(self.north, rights=rights, name=name)
            expected = {f"Beleg {name}"} | ({"Beleg library"} if name == "training" else set())
            self.assertEqual(set(self.found(user)), expected, name)
            elsewhere = self.staff(self.west, rights=rights, name=f"{name}-west")
            UserDepartmentRole.objects.create(user=elsewhere, department=self.north)
            self.assertEqual(set(self.found(elsewhere)), expected - {f"Beleg {name}"}, name)

    def test_files_without_a_page_are_left_out(self):
        template = TrainingTemplate.objects.create(
            title="Vorlage", start_time=datetime.time(18), end_time=datetime.time(20), department=self.north
        )
        block = TrainingTemplateBlock.objects.create(template=template, title="Teil", duration_minutes=5)
        Attachment.objects.create(content_object=block, name="Beleg template")
        gone = Attachment.objects.create(content_object=self.nils, name="Beleg gone")
        Attachment.objects.filter(pk=gone.pk).update(object_id=999999)
        self.assertEqual(self.found(self.admin), self.targets)


class FireBrigadeTests(KindTestCase):
    """Operations, equipment and address book: modules that can be switched off."""

    def setUp(self):
        super().setUp()
        self.devices = EquipmentGroup.objects.get(code="GAS")
        self.vehicles = EquipmentGroup.objects.get(code="FZG")

    def asset(self, name="Zephyrmaske", department=None, **fields):
        fields.setdefault("group", self.devices)
        return Asset.objects.create(name=name, department=department or self.north, **fields)

    def operation(self, department=None, **fields):
        fields.setdefault("alarm_at", timezone.now())
        return Operation.objects.create(department=department or self.north, keyword="Zephyrbrand", **fields)

    def module(self, key, enabled):
        global_preferences_registry.manager()[f"modules__{key}"] = enabled

    def test_switched_off_modules_do_not_exist_for_the_search(self):
        record = self.operation(number="E-77")
        briefing = record.department.briefings.create(title="Zephyrkunde", starts_at=timezone.now())
        self.asset(barcode="4711")
        contact = Contact.objects.create(company="Zephyr GmbH")
        self.assertEqual(len(self.everything(self.call(self.admin, query="zephyr"))), 4)
        for key in ("operations", "equipment", "contacts"):
            self.module(key, False)
        data = self.call(self.admin, query="zephyr")
        self.assertEqual(self.everything(data), ["Zephyrkunde"])
        offered = {entry["kind"] for entry in data["kinds"]}
        self.assertFalse(offered & {"operation", "asset", "asset_set", "workshop", "contact"})
        self.assertIn("briefing", offered)
        self.preview(self.admin, "operation", record, status=404)
        self.preview(self.admin, "contact", contact, status=404)
        for code in ("4711", "E-77"):
            self.assertEqual(self.call(self.admin, "code/", code=code)["results"], [])
        items = [{"kind": "operation", "id": record.pk}, {"kind": "briefing", "id": briefing.pk}]
        self.assertEqual(
            [hit["kind"] for hit in self.call(self.admin, "recent/", items=items)["results"]], ["briefing"]
        )

    def test_operations_latest_first_and_only_own_departments(self):
        now = timezone.now()
        old = self.operation(number="E-1", alarm_at=now - datetime.timedelta(days=9))
        new = self.operation(number="E-2", alarm_at=now)
        foreign = self.operation(self.south, number="E-3")
        user = self.staff(self.north, rights=("view_operation",))
        hits = self.call(user, query="zephyrbrand", department=self.north.pk)["groups"][0]["results"]
        self.assertEqual([hit["to"] for hit in hits], [f"/einsaetze/{new.pk}", f"/einsaetze/{old.pk}"])
        self.preview(user, "operation", foreign, status=404)

    def test_equipment_is_found_by_the_number_on_its_label(self):
        first = self.asset(number="0004")
        self.asset(number="0005")
        for path, body in (("code/", {"code": "gas-0004"}), ("code/", {"code": "0004"})):
            self.assertEqual([hit["id"] for hit in self.call(self.admin, path, **body)["results"]], [first.pk])
        hit = self.call(self.admin, query="GAS-0004")["groups"][0]["results"][0]
        self.assertEqual(
            (hit["id"], hit["exact_code"], hit["to"]), (first.pk, True, f"/geraete/bestand?asset={first.pk}")
        )

    def test_vehicles_open_their_own_page_and_retired_pieces_are_missing(self):
        vehicle = self.asset("Zephyrwagen", group=self.vehicles, plate="AB-FW 1")
        self.asset("Zephyraltgerät", status=Asset.Status.RETIRED)
        hits = self.call(self.admin, query="zephyr")["groups"][0]["results"]
        self.assertEqual([hit["to"] for hit in hits], [f"/geraete/fahrzeuge?id={vehicle.pk}"])

    def test_equipment_groups_of_a_role_limit_the_hits(self):
        user = self.staff(self.north, rights=("view_asset",))
        GroupAccess.objects.create(
            role=Role.objects.get(name="staff JN"), group=self.vehicles, level=GroupAccess.Level.VIEW
        )
        mask = self.asset()
        self.asset("Zephyrwagen", group=self.vehicles)
        self.assertEqual(self.everything(self.call(user, query="zephyr")), ["Zephyrwagen"])
        self.preview(user, "asset", mask, status=404)

    def test_holder_is_named_only_to_those_who_see_the_member(self):
        record = self.asset(member=self.lena)
        self.assertIn("Lena Krüger", str(self.preview(self.admin, "asset", record)["facts"]))
        self.assertEqual(self.action_keys(self.admin, "asset", record), ["member"])
        keeper = self.staff(self.north, rights=("view_asset",))
        self.assertNotIn("Krüger", str(self.preview(keeper, "asset", record)))

    def test_set_names_only_visible_pieces(self):
        bundle = AssetSet.objects.create(name="Zephyrset", barcode="SET-1")
        self.asset(bundle=bundle)
        self.asset("Fremdteil", self.south, bundle=bundle)
        keeper = self.staff(self.north, rights=("view_asset",))
        facts = str(self.preview(keeper, "asset_set", bundle)["facts"])
        self.assertIn("Zephyrmaske", facts)
        self.assertNotIn("Fremdteil", facts)

    def test_address_book_needs_the_right_for_the_whole_organisation(self):
        contact = Contact.objects.create(company="Zephyr GmbH", iban="DE00ZEPHYR", phone_private="0171 998877")
        Contact.objects.create(company="Zephyr alt", archived_at=timezone.localdate())
        local = self.staff(self.north, rights=("view_contact",))
        self.assertEqual(self.everything(self.call(local, query="zephyr")), [])
        self.preview(local, "contact", contact, status=404)
        reader = self.staff(self.north, rights=(), name="reader")
        reader.user_permissions.add(Permission.objects.get(codename="view_contact"))
        self.assertEqual(self.everything(self.call(reader, query="zephyr")), ["Zephyr GmbH"])
        for private in ("DE00ZEPHYR", "0171998877"):
            self.assertEqual(self.everything(self.call(reader, query=private)), [])
            self.assertNotIn(private, str(self.preview(reader, "contact", contact)))
