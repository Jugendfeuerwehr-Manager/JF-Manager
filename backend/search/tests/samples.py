"""One record per search kind for the rights test. A new provider needs an entry here."""

import datetime

from inventory.models import Category, Item, ItemVariant
from members.models import Member, Parent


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


SAMPLES = {
    "member": (member, "/api/v1/members/{}/"),
    "parent": (parent, "/api/v1/parents/{}/"),
    "item": (item, "/api/v1/inventory/items/{}/"),
}
