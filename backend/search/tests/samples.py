"""One record per search kind for the rights test. A new provider needs an entry here."""

import datetime

from django.utils import timezone

from admissions.models import AdmissionForm, AdmissionFormVersion, Application
from contacts.models import Contact, ContactPerson
from documents.models import DocumentTemplate
from equipment.models import Asset, AssetSet, EquipmentGroup, Workshop
from inventory.models import Category, Item, ItemVariant
from members.models import Attachment, Group, Member, MemberList, MemberListEntry, Parent
from operations.models import Briefing, DiaryEntry, Operation
from orders.models import Order, OrderableItem, OrderItem, OrderStatus
from qualifications.models import Qualification, QualificationType, SpecialTask, SpecialTaskType
from servicebook.models import Service
from training.models import LibraryBlock, LibraryBlockCategory, LibraryBlockTag, TrainingBlock, TrainingSession


def member(department, words):
    record = Member.objects.create(
        name=words("name"),
        lastname=words("lastname"),
        email=words("email"),
        street=words("street"),
        zip_code=words("zip"),
        city=words("city"),
        phone=words.number("phone"),
        mobile=words.number("mobile"),
        notes=words("notes"),
        health_notes=words("health"),
        identityCardNumber=words("card"),
        extra_fields={"free": words("extra")},
        birthday=datetime.date(2012, 5, 3),
    )
    record.departments.add(department)
    return record


def parent(department, words):
    child = Member.objects.create(name="Kind", lastname="Beispiel")
    child.departments.add(department)
    record = Parent.objects.create(
        name=words("name"),
        lastname=words("lastname"),
        email=words("email"),
        email2=words("email2"),
        street=words("street"),
        city=words("city"),
        phone=words.number("phone"),
        mobile=words.number("mobile"),
        notes=words("notes"),
    )
    record.children.add(child)
    return record


def item(department, words):
    record = Item.objects.create(
        name=words("name"),
        category=Category.objects.create(name=words("category")),
        identifier1=words("identifier1"),
        identifier2=words("identifier2"),
        attributes={"marke": words("attribute")},
        is_variant_parent=True,
        department=department,
    )
    ItemVariant.objects.create(parent_item=record, sku=words("sku"), variant_attributes={"größe": words("size")})
    return record


def _person(department, words):
    record = Member.objects.create(name=words("name"), lastname=words("lastname"))
    record.departments.add(department)
    return record


def service(department, words):
    start = timezone.now()
    return Service.objects.create(
        topic=words("topic"),
        place=words("place"),
        description=words("description"),
        events=words("events"),
        start=start,
        end=start + datetime.timedelta(hours=2),
        department=department,
    )


def training_session(department, words):
    record = TrainingSession.objects.create(
        title=words("title"),
        location=words("location"),
        description=words("description"),
        notes=words("notes"),
        publish_justification=words("justification"),
        status=TrainingSession.Status.PUBLISHED,
        date=timezone.localdate(),
        start_time=datetime.time(18),
        end_time=datetime.time(20),
        department=department,
    )
    TrainingBlock.objects.create(session=record, title=words("block"), duration_minutes=30)
    return record


def library_block(department, words):
    record = LibraryBlock.objects.create(
        title=words("title"),
        description=words("description"),
        content=words("content"),
        learning_objective=words("objective"),
        safety_notes=words("safety"),
        category=LibraryBlockCategory.objects.create(name=words("category")),
    )
    record.tags.add(LibraryBlockTag.objects.create(name=words("tag")))
    return record


def order(department, words):
    record = Order.objects.create(member=_person(department, words), notes=words("notes"), department=department)
    status, _ = OrderStatus.objects.get_or_create(code="ZQ", defaults={"name": "Test"})
    article = OrderableItem.objects.create(name=words("article"), category=words("category"))
    OrderItem.objects.create(order=record, item=article, status=status, size=words("size"), notes=words("line"))
    return record


def group(department, words):
    return Group.objects.create(name=words("name"), department=department)


def member_list(department, words):
    record = MemberList.objects.create(name=words("name"), description=words("description"), department=department)
    entry = Member.objects.create(name=words("member"), lastname="Beispiel")
    entry.departments.add(department)
    MemberListEntry.objects.create(member_list=record, member=entry, notes=words("entry"))
    return record


def qualification(department, words):
    return Qualification.objects.create(
        type=QualificationType.objects.create(name=words("type"), description=words("type_description")),
        member=_person(department, words),
        date_acquired=datetime.date(2025, 1, 1),
        issued_by=words("issuer"),
        note=words("note"),
    )


def special_task(department, words):
    return SpecialTask.objects.create(
        task=SpecialTaskType.objects.create(name=words("task"), description=words("task_description")),
        member=_person(department, words),
        start_date=datetime.date(2025, 1, 1),
        note=words("note"),
    )


def application(department, words):
    form = AdmissionForm.objects.create(title="Aufnahme", department=department)
    version = AdmissionFormVersion.objects.create(
        form=form, version=1, title="Aufnahme", signature_mode="none", schema={"sections": []}, schema_hash="0"
    )
    return Application.objects.create(
        form_version=version,
        department=department,
        applicant_name=words("applicant"),
        answers={"health": words("answer")},
        submitted_at=timezone.now(),
    )


def document_template(department, words):
    return DocumentTemplate.objects.create(
        name=words("name"),
        description=words("description"),
        original_filename=words("filename"),
        file="documents/sample.docx",
        department=department,
    )


def attachment(department, words):
    owner = Member.objects.create(name="Kind", lastname="Beispiel")
    owner.departments.add(department)
    return Attachment.objects.create(content_object=owner, name=words("name"), description=words("description"))


def operation(department, words):
    record = Operation.objects.create(
        department=department,
        alarm_at=timezone.now(),
        keyword=words("keyword"),
        kind=words("kind"),
        number=words("number"),
        place_object=words("object"),
        street=words("street"),
        city=words("city"),
        district=words("district"),
        leader=words("leader"),
        place_note=words("place_note"),
        report=words("report"),
        notes=words("notes"),
    )
    DiaryEntry.objects.create(operation=record, at=timezone.now(), message=words("diary"))
    return record


def briefing(department, words):
    return Briefing.objects.create(
        department=department,
        starts_at=timezone.now(),
        title=words("title"),
        number=words("number"),
        kind=words("kind"),
        place=words("place"),
        topic=words("topic"),
        leader=words("leader"),
        report=words("report"),
    )


def asset(department, words):
    return Asset.objects.create(
        department=department,
        group=EquipmentGroup.objects.create(code=words("group"), name=words("group_name")),
        member=_person(department, words),
        name=words("asset"),
        number=words("number"),
        barcode=words("barcode"),
        barcode2=words("barcode2"),
        inventory_number=words("inventory"),
        serial_number=words("serial"),
        plate=words("plate"),
        model=words("model"),
        category=words("category"),
        manufacturer=words("manufacturer"),
        location=words("location"),
        notes=words("notes"),
        fuel_pin=words("pin"),
    )


def asset_set(department, words):
    record = AssetSet.objects.create(name=words("name"), barcode=words("barcode"), notes=words("notes"))
    group = EquipmentGroup.objects.create(code=words("group"), name="Test")
    Asset.objects.create(department=department, group=group, name=words("piece"), bundle=record)
    return record


def workshop(department, words):
    return Workshop.objects.create(name=words("name"), description=words("description"))


def contact(department, words):
    record = Contact.objects.create(
        department=department,
        company=words("company"),
        short_name=words("short"),
        first_name=words("first"),
        last_name=words("last"),
        number=words("number"),
        city=words("city"),
        phone_work=words.number("phone"),
        mobile_work=words.number("mobile"),
        email_work=words("email"),
        phone_private=words.number("private"),
        notes=words("notes"),
        iban=words("iban"),
    )
    ContactPerson.objects.create(contact=record, first_name=words("person_first"), last_name=words("person_last"))
    return record


SAMPLES = {
    "member": (member, "/api/v1/members/{}/"),
    "parent": (parent, "/api/v1/parents/{}/"),
    "item": (item, "/api/v1/inventory/items/{}/"),
    "service": (service, "/api/v1/servicebook/services/{}/"),
    "training_session": (training_session, "/api/v1/training/sessions/{}/"),
    "library_block": (library_block, "/api/v1/training/library/{}/"),
    "order": (order, "/api/v1/orders/{}/"),
    "group": (group, "/api/v1/groups/{}/"),
    "member_list": (member_list, "/api/v1/member-lists/{}/"),
    "qualification": (qualification, "/api/v1/qualifications/{}/"),
    "special_task": (special_task, "/api/v1/qualifications/specialtasks/{}/"),
    "application": (application, "/api/v1/admissions/applications/{}/"),
    "document_template": (document_template, "/api/v1/document-templates/{}/"),
    "attachment": (attachment, "/api/v1/attachments/{}/"),
    "operation": (operation, "/api/v1/operations/{}/"),
    "briefing": (briefing, "/api/v1/operations/briefings/{}/"),
    "asset": (asset, "/api/v1/equipment/assets/{}/"),
    "asset_set": (asset_set, "/api/v1/equipment/sets/{}/"),
    "workshop": (workshop, "/api/v1/equipment/workshops/{}/"),
    "contact": (contact, "/api/v1/contacts/{}/"),
}
