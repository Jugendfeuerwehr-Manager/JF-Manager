"""Adressbuch (``ADR_STAMM``, ``LIF_STAMM``) und Orte (``PAR_ORT``) zwischen MPF und JF Manager.

MPF → JF Manager: ``contacts`` bzw. ``places`` (gebündelt); Löschungen über ``delete``. Eine in MPF gelöschte Adresse,
die im JF Manager noch mit Geräten oder Prüfungen verknüpft ist, wird archiviert statt gelöscht.
JF Manager → MPF: jede Änderung als Ausgangsereignis; neue Adressen legt der Connector an (Lieferant → ``LIF_STAMM``,
sonst ``ADR_STAMM``) und verknüpft sie (``bind``).
"""

from datetime import date

from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.utils import timezone

from contacts.models import Contact, Place
from external_sync.models import SyncBinding

from .origin import sync_origin

ObjectType = SyncBinding.ObjectType
TEXT_FIELDS = (
    "company",
    "short_name",
    "number",
    "extra1",
    "extra2",
    "salutation",
    "first_name",
    "last_name",
    "function",
    "street",
    "postal_code",
    "city",
    "district",
    "country",
    "phone_work",
    "phone_private",
    "mobile_work",
    "mobile_private",
    "fax_work",
    "fax_private",
    "email_work",
    "email_private",
    "website",
    "reference",
    "notes",
    "customer_number",
    "creditor_number",
    "vat_id",
    "payment_terms",
    "delivery_terms",
    "online_shop",
    "account_holder",
    "iban",
    "bic",
    "bank",
)
PLACE_FIELDS = ("postal_code", "city", "district", "dialing_code")
PERSON_FIELDS = ("salutation", "first_name", "last_name", "function", "phone", "mobile", "email", "notes")


def _apply_people(contact, people):
    """Ansprechpersonen aus MPF (``ADR_ANSPR``/``LIF_ANSPR``) in Reihenfolge übernehmen."""
    from contacts.models import ContactPerson

    current = list(contact.people.all())
    for position, data in enumerate(people):
        person = current[position] if position < len(current) else ContactPerson(contact=contact)
        for field in PERSON_FIELDS:
            setattr(person, field, _limited(ContactPerson, field, data.get(field)))
        person.sort_order = position
        person.save()
    for person in current[len(people) :]:
        person.delete()


def _limited(model, field, value):
    max_length = model._meta.get_field(field).max_length
    text = str(value or "").strip()
    return text[:max_length] if max_length else text


def _list(value):
    if not isinstance(value, list):
        return []
    return [str(v).strip()[:60] for v in value if str(v or "").strip()]


def _department_id(job, external):
    if not external:
        return None
    from departments.models import Department

    binding = job.bindings.filter(object_type=ObjectType.DEPARTMENT, external_id=f"PER:{external}").first()
    if binding is None:
        binding = job.bindings.filter(object_type=ObjectType.DEPARTMENT, external_id__endswith=f":{external}").first()
    return binding.object_id if binding and Department.objects.filter(pk=binding.object_id).exists() else None


def _bindings(job, object_type, external_ids):
    return {b.external_id: b for b in job.bindings.filter(object_type=object_type, external_id__in=external_ids)}


def apply_contacts(job, items):
    content_type = ContentType.objects.get_for_model(Contact)
    results = []
    with sync_origin(job.pk), transaction.atomic():
        bindings = _bindings(job, ObjectType.CONTACT, [str(i.get("external_id")) for i in items])
        existing = Contact.objects.in_bulk([b.object_id for b in bindings.values()])
        for item in items:
            external_id = str(item["external_id"])
            fields = item.get("fields") or {}
            binding = bindings.get(external_id)
            contact = existing.get(binding.object_id) if binding else None
            created = contact is None
            contact = contact or Contact()
            for field in TEXT_FIELDS:
                if field in fields:
                    setattr(contact, field, _limited(Contact, field, fields.get(field)))
            contact.is_supplier = external_id.startswith("LIF_STAMM:")
            if "categories" in fields:
                contact.categories = _list(fields.get("categories"))
            if "usage" in fields:
                contact.usage = _list(fields.get("usage"))
            if "discount" in fields:
                try:
                    contact.discount = (
                        max(0, min(100, int(fields["discount"]))) if fields["discount"] not in (None, "") else None
                    )
                except (TypeError, ValueError):
                    contact.discount = None
            if "archived_at" in fields:
                contact.archived_at = (
                    date.fromisoformat(fields["archived_at"][:10]) if fields.get("archived_at") else None
                )
            if "department_external_id" in item:
                contact.department_id = _department_id(job, item.get("department_external_id"))
            if not (contact.company or contact.first_name or contact.last_name):
                contact.company = contact.short_name or "Ohne Namen"
            contact.save()
            if isinstance(fields.get("people"), list):
                _apply_people(contact, [p for p in fields["people"] if isinstance(p, dict)])
            if binding is None:
                SyncBinding.objects.update_or_create(
                    job=job,
                    object_type=ObjectType.CONTACT,
                    external_id=external_id,
                    defaults={
                        "content_type": content_type,
                        "object_id": contact.pk,
                        "external_name": contact.display_name[:255],
                        "last_seen_at": timezone.now(),
                    },
                )
            results.append(
                {"external_id": external_id, "jfm_id": contact.pk, "status": "created" if created else "updated"}
            )
    return {"results": results}


def delete_contact(job, external_id):
    with sync_origin(job.pk), transaction.atomic():
        binding = job.bindings.filter(object_type=ObjectType.CONTACT, external_id=external_id).first()
        if binding is None:
            return {"status": "unknown"}
        contact = Contact.objects.filter(pk=binding.object_id).first()
        binding.delete()
        if contact is None:
            return {"status": "deleted"}
        if contact.manufactured_assets.exists() or contact.supplied_assets.exists() or contact.inspections.exists():
            contact.archived_at = contact.archived_at or timezone.localdate()
            contact.save(update_fields=["archived_at", "updated_at"])
            return {"status": "archived"}
        contact.delete()
        return {"status": "deleted"}


def serialize_contact(contact, job):
    fields = {field: getattr(contact, field) or "" for field in TEXT_FIELDS}
    fields.update(
        {
            "is_supplier": contact.is_supplier,
            "categories": list(contact.categories or []),
            "discount": contact.discount,
            "archived_at": contact.archived_at.isoformat() if contact.archived_at else None,
        }
    )
    department = ""
    if job is not None and contact.department_id:
        department = (
            job.bindings.filter(object_type=ObjectType.DEPARTMENT, object_id=contact.department_id)
            .values_list("external_id", flat=True)
            .first()
            or ""
        )
    fields["people"] = [
        {field: getattr(person, field) or "" for field in PERSON_FIELDS} for person in contact.people.all()
    ]
    fields["department_external_id"] = department.split(":", 1)[1] if ":" in department else ""
    return {
        "jfm_id": contact.pk,
        "updated_at": contact.updated_at.isoformat() if contact.updated_at else None,
        "fields": fields,
    }


def contact_external_id(job, contact_id):
    """Externe ID (``ADR_STAMM:…``/``LIF_STAMM:…``) einer verknüpften Adresse, sonst ``""``."""
    if job is None or not contact_id:
        return ""
    return (
        job.bindings.filter(object_type=ObjectType.CONTACT, object_id=contact_id)
        .values_list("external_id", flat=True)
        .first()
        or ""
    )


def contact_ids(job, external_ids):
    """Externe IDs → JF-Manager-IDs der Adressen (nur verknüpfte)."""
    wanted = [e for e in external_ids if e]
    if not wanted:
        return {}
    return dict(
        job.bindings.filter(object_type=ObjectType.CONTACT, external_id__in=wanted).values_list(
            "external_id", "object_id"
        )
    )


# --- Orte ---------------------------------------------------------------------------------------


def apply_places(job, items):
    content_type = ContentType.objects.get_for_model(Place)
    results = []
    with sync_origin(job.pk), transaction.atomic():
        bindings = _bindings(job, ObjectType.PLACE, [str(i.get("external_id")) for i in items])
        bound = set(job.bindings.filter(object_type=ObjectType.PLACE).values_list("object_id", flat=True))
        for item in items:
            external_id = str(item["external_id"])
            fields = item.get("fields") or {}
            city = _limited(Place, "city", fields.get("city"))
            if not city:
                results.append({"external_id": external_id, "status": "error", "error": "Ort fehlt."})
                continue
            binding = bindings.get(external_id)
            place = Place.objects.filter(pk=binding.object_id).first() if binding else None
            if place is None:  # gleicher Ort schon im JF Manager (noch nicht verknüpft) → übernehmen
                place = (
                    Place.objects.filter(
                        postal_code=_limited(Place, "postal_code", fields.get("postal_code")), city__iexact=city
                    )
                    .exclude(pk__in=bound)
                    .first()
                )
            created = place is None
            place = place or Place()
            for field in PLACE_FIELDS:
                setattr(place, field, _limited(Place, field, fields.get(field)))
            place.save()
            bound.add(place.pk)
            if binding is None:
                SyncBinding.objects.update_or_create(
                    job=job,
                    object_type=ObjectType.PLACE,
                    external_id=external_id,
                    defaults={
                        "content_type": content_type,
                        "object_id": place.pk,
                        "external_name": str(place)[:255],
                        "last_seen_at": timezone.now(),
                    },
                )
            results.append(
                {"external_id": external_id, "jfm_id": place.pk, "status": "created" if created else "updated"}
            )
    return {"results": results}


def delete_place(job, external_id):
    with sync_origin(job.pk), transaction.atomic():
        binding = job.bindings.filter(object_type=ObjectType.PLACE, external_id=external_id).first()
        if binding is None:
            return {"status": "unknown"}
        Place.objects.filter(pk=binding.object_id).delete()
        binding.delete()
        return {"status": "deleted"}


def serialize_place(place, job):
    return {
        "jfm_id": place.pk,
        "updated_at": place.updated_at.isoformat() if place.updated_at else None,
        "fields": {field: getattr(place, field) or "" for field in PLACE_FIELDS},
    }
