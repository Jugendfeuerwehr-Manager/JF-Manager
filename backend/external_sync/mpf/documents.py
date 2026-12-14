"""Prüfungen und Dokumente zwischen MPF und JF Manager.

PAR_PRUEF → QualificationType, PER_PRUEF → Qualification (Bestanden-Flag → ``passed``): Spiegel der MPF-Daten.
Dokumente laufen in beide Richtungen: ``*_DOKU`` + DMS-Datei ↔ Attachment an der Qualification bzw. am Mitglied.
Ein Upload im JF Manager an einem verknüpften Objekt wird als Ausgangsereignis gemeldet; der Connector holt den
Inhalt (``attachment_content``) und legt ihn in der DMS-Ablage ab.
"""

import base64
import binascii
import hashlib

from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework.exceptions import ValidationError as DrfValidationError

from external_sync.models import SyncBinding
from members.models import Attachment, Member
from qualifications.models import Qualification, QualificationType

from .apply import ApplyError, _bind, find_binding
from .origin import sync_origin

ObjectType = SyncBinding.ObjectType


def _touch(binding):
    binding.is_deleted_in_source = False
    binding.last_seen_at = timezone.now()
    binding.save(update_fields=["is_deleted_in_source", "last_seen_at", "updated_at"])


def _bound_object(job, object_type, external_id):
    binding = find_binding(job, object_type, external_id)
    if binding is None:
        return None, None
    obj = binding.content_object
    if obj is None:  # im JF Manager gelöscht
        binding.delete()
        return None, None
    return binding, obj


def apply_qualification_type(job, external_id, fields):
    name = str(fields.get("name") or "").strip()[:200]
    if not name:
        raise ApplyError("Prüfart ohne Namen.")
    validity = fields.get("validity_period")
    validity = int(validity) if validity else None
    with sync_origin(job.pk), transaction.atomic():
        binding, obj = _bound_object(job, ObjectType.QUALIFICATION_TYPE, external_id)
        created = False
        if obj is None:
            # Gleichnamigen, noch nicht verknüpften Typ übernehmen statt doppelt anzulegen.
            type_ct = ContentType.objects.get_for_model(QualificationType)
            bound_ids = job.bindings.filter(content_type=type_ct).values_list("object_id", flat=True)
            obj = QualificationType.objects.filter(name__iexact=name).exclude(pk__in=bound_ids).first()
            if obj is None:
                obj = QualificationType(is_medical=bool(fields.get("is_medical", False)))
                created = True
        obj.name = name
        obj.expires = validity is not None
        obj.validity_period = validity
        if "description" in fields:
            obj.description = str(fields.get("description") or "")
        if fields.get("category") in QualificationType.Category.values:
            obj.category = fields["category"]
        if "short_name" in fields:
            obj.short_name = str(fields.get("short_name") or "").strip()[:10]
        obj.save()
        if binding is None:
            _bind(job, ObjectType.QUALIFICATION_TYPE, external_id, obj, name)
        else:
            _touch(binding)
        return {"status": "created" if created else "updated", "jfm_id": obj.pk, "is_medical": obj.is_medical}


def apply_qualification(job, external_id, fields):
    member_binding = find_binding(job, ObjectType.MEMBER, str(fields.get("member_external_id", "")))
    if member_binding is None or member_binding.content_object is None:
        raise ApplyError("Mitglied ist nicht verknüpft.")
    type_binding = find_binding(job, ObjectType.QUALIFICATION_TYPE, str(fields.get("type_external_id", "")))
    if type_binding is None or type_binding.content_object is None:
        raise ApplyError("Prüfart ist nicht verknüpft.")
    if not fields.get("date_acquired"):
        raise ApplyError("Prüfdatum fehlt.")
    with sync_origin(job.pk), transaction.atomic():
        binding, obj = _bound_object(job, ObjectType.QUALIFICATION, external_id)
        created = obj is None
        if created:
            obj = Qualification()
        obj.member_id = member_binding.object_id
        obj.user = None
        obj.type_id = type_binding.object_id
        try:
            date_field = Qualification._meta.get_field("date_acquired")
            obj.date_acquired = date_field.to_python(fields["date_acquired"])
            # Leeres Ablaufdatum: aus der Gültigkeitsdauer des Typs neu berechnen (Qualification.clean).
            obj.date_expires = date_field.to_python(fields.get("date_expires") or None)
        except ValidationError as exc:
            raise ApplyError("; ".join(exc.messages)) from exc
        passed = fields.get("passed")
        obj.passed = None if passed is None else bool(passed)
        obj.issued_by = str(fields.get("issued_by") or "")[:200]
        obj.note = str(fields.get("note") or "")
        obj.save()
        if binding is None:
            _bind(job, ObjectType.QUALIFICATION, external_id, obj, str(obj))
        else:
            _touch(binding)
        return {"status": "created" if created else "updated", "jfm_id": obj.pk}


def _owner(job, owner_type, owner_external_id):
    if owner_type not in (ObjectType.QUALIFICATION, ObjectType.MEMBER, ObjectType.ASSET, ObjectType.ASSET_INSPECTION):
        raise ApplyError(f"Anhänge an '{owner_type}' werden nicht unterstützt.")
    binding = find_binding(job, owner_type, owner_external_id)
    owner = binding.content_object if binding else None
    if owner is None:
        raise ApplyError(f"{owner_type} {owner_external_id} ist nicht verknüpft.")
    return owner


def apply_attachment(job, external_id, payload):
    """Zweistufig: ohne ``content`` prüft der Server nur, ob die Datei (gleicher SHA-1) schon da ist
    (``unchanged``/``bound``) oder gebraucht wird (``need_content``); mit ``content`` (Base64) wird sie angelegt."""
    sha1 = str(payload.get("sha1") or "").lower()
    if len(sha1) != 40:
        raise ApplyError("SHA-1 fehlt.")
    owner = _owner(job, payload.get("owner_type"), str(payload.get("owner_external_id", "")))
    owner_ct = ContentType.objects.get_for_model(type(owner))
    name = str(payload.get("name") or "Dokument")[:255]
    with sync_origin(job.pk), transaction.atomic():
        binding, current = _bound_object(job, ObjectType.ATTACHMENT, external_id)
        if current is not None and current.sha1 == sha1 and current.object_id == owner.pk:
            if current.name != name or current.description != (payload.get("description") or ""):
                current.name = name
                current.description = str(payload.get("description") or "")
                current.save(update_fields=["name", "description"])
            _touch(binding)
            return {"status": "unchanged", "jfm_id": current.pk}
        if current is None:
            # Gleiche Datei hängt schon am Objekt (z. B. manuell hochgeladen oder anderer Verknüpfungsweg).
            same = Attachment.objects.filter(content_type=owner_ct, object_id=owner.pk, sha1=sha1).first()
            if (
                same is not None
                and not job.bindings.filter(
                    content_type=ContentType.objects.get_for_model(Attachment), object_id=same.pk
                ).exists()
            ):
                _bind(job, ObjectType.ATTACHMENT, external_id, same, name)
                return {"status": "bound", "jfm_id": same.pk}
        content = payload.get("content")
        if not content:
            return {"status": "need_content"}
        try:
            data = base64.b64decode(content, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ApplyError("Dateiinhalt ist kein gültiges Base64.") from exc
        if hashlib.sha1(data).hexdigest() != sha1:
            raise ApplyError("SHA-1 des Inhalts stimmt nicht.")
        if current is not None and current.object_id == owner.pk and current.content_type_id == owner_ct.pk:
            # Neue Revision in MPF: als neue Fassung übernehmen, die bisherige bleibt als Version erhalten.
            from members.attachment_versions import replace

            try:
                replace(current, ContentFile(data, name=name), None, note="Neue Revision aus MPF")
            except (ValidationError, DrfValidationError) as exc:
                detail = exc.messages if isinstance(exc, ValidationError) else exc.detail
                raise ApplyError(f"Datei abgelehnt: {detail}") from exc
            Attachment.objects.filter(pk=current.pk).update(
                name=name,
                description=str(payload.get("description") or ""),
                external_ref=str(payload.get("external_ref") or "")[:255] or current.external_ref,
            )
            binding.external_name = name
            binding.save(update_fields=["external_name", "updated_at"])
            _touch(binding)
            return {"status": "replaced", "jfm_id": current.pk}
        attachment = Attachment(
            content_object=owner,
            name=name,
            description=str(payload.get("description") or ""),
            sha1=sha1,
            external_ref=str(payload.get("external_ref") or "")[:255],
        )
        attachment.file = ContentFile(data, name=name)
        try:
            attachment.save()
        except (ValidationError, DrfValidationError) as exc:
            detail = exc.messages if isinstance(exc, ValidationError) else exc.detail
            raise ApplyError(f"Datei abgelehnt: {detail}") from exc
        if current is not None:  # neue Revision ersetzt die alte
            current.file.delete(save=False)
            current.delete()
            binding.content_object = attachment
            binding.external_name = name
            binding.save(update_fields=["object_id", "content_type", "external_name", "updated_at"])
            _touch(binding)
            return {"status": "replaced", "jfm_id": attachment.pk}
        _bind(job, ObjectType.ATTACHMENT, external_id, attachment, name)
        return {"status": "created", "jfm_id": attachment.pk}


def apply_attachment_version(job, external_id, payload):
    """Frühere MPF-Revision (``SYS_DMS_REV``) eines verknüpften Dokuments als Version übernehmen.

    Zweistufig wie :func:`apply_attachment`: ohne ``content`` nur prüfen (``unchanged``/``need_content``). Die
    Versionsnummern folgen danach der zeitlichen Reihenfolge; die aktuelle Fassung bleibt die neueste."""
    from members.models import AttachmentVersion

    sha1 = str(payload.get("sha1") or "").lower()
    if len(sha1) != 40:
        raise ApplyError("SHA-1 fehlt.")
    _binding, attachment = _bound_object(job, ObjectType.ATTACHMENT, external_id)
    if attachment is None:
        raise ApplyError(f"Dokument {external_id} ist nicht verknüpft.")
    if attachment.sha1 == sha1 or attachment.versions.filter(sha1=sha1).exists():
        return {"status": "unchanged", "jfm_id": attachment.pk}
    content = payload.get("content")
    if not content:
        return {"status": "need_content"}
    try:
        data = base64.b64decode(content, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ApplyError("Dateiinhalt ist kein gültiges Base64.") from exc
    if hashlib.sha1(data).hexdigest() != sha1:
        raise ApplyError("SHA-1 des Inhalts stimmt nicht.")
    created_at = parse_datetime(str(payload.get("created_at") or "")) or attachment.uploaded_at or timezone.now()
    if timezone.is_naive(created_at):
        created_at = timezone.make_aware(created_at)
    hdz = str(payload.get("hdz") or "").strip()
    with sync_origin(job.pk), transaction.atomic():
        locked = Attachment.objects.select_for_update().get(pk=attachment.pk)
        top = locked.versions.order_by("-number").values_list("number", flat=True).first() or 0
        version = AttachmentVersion(
            attachment=locked,
            number=top + 1000,  # vorläufig; unten nach Datum neu nummeriert
            file_size=len(data),
            mime_type=str(payload.get("mime") or locked.mime_type or "")[:100],
            sha1=sha1,
            created_at=created_at,
            note=(f"Revision aus MPF ({hdz})" if hdz else "Revision aus MPF")[:200],
            replaced_at=created_at,
            replaced_note="",
        )
        version.file.save(locked.file.name.rsplit("/", 1)[-1] if locked.file else locked.name, ContentFile(data), save=False)
        version.save()
        _renumber(locked)
    return {"status": "created", "jfm_id": attachment.pk}


def _renumber(attachment):
    """Versionen nach Datum durchnummerieren (1 = älteste); zwei Schritte wegen der Eindeutigkeit je Anhang."""
    from django.db.models import F

    versions = list(attachment.versions.order_by("created_at", "pk"))
    attachment.versions.update(number=F("number") + 100000)
    for position, version in enumerate(versions, start=1):
        type(version).objects.filter(pk=version.pk).update(number=position)


def attachment_owner(job, attachment):
    """(Objekttyp, externe ID) des verknüpften Besitzers - None, wenn der Anhang nicht im Abgleich liegt."""
    from equipment.models import Asset, AssetInspection

    owner_types = {
        Qualification: ObjectType.QUALIFICATION,
        Member: ObjectType.MEMBER,
        Asset: ObjectType.ASSET,
        AssetInspection: ObjectType.ASSET_INSPECTION,
    }
    object_type = owner_types.get(attachment.content_type.model_class())
    if object_type is None:
        return None
    external_id = (
        job.bindings.filter(
            object_type=object_type,
            content_type=attachment.content_type,
            object_id=attachment.object_id,
        )
        .values_list("external_id", flat=True)
        .first()
    )
    return (object_type, external_id) if external_id else None


def serialize_attachment(attachment, job):
    owner = attachment_owner(job, attachment) if job else None
    return {
        "jfm_id": attachment.pk,
        "updated_at": attachment.uploaded_at.isoformat() if attachment.uploaded_at else None,
        "fields": {
            "owner_type": owner[0] if owner else "",
            "owner_external_id": owner[1] if owner else "",
            "name": attachment.name,
            "description": attachment.description or "",
            "sha1": attachment.sha1,
            "size": attachment.file_size or 0,
            "mime": attachment.mime_type or "application/octet-stream",
            "uploaded_at": timezone.localtime(attachment.uploaded_at).date().isoformat()
            if attachment.uploaded_at
            else None,
        },
    }


def attachment_content(job, jfm_id):
    """Dateiinhalt für den Connector - nur für Anhänge an Objekten, die dieser Job abgleicht."""
    attachment = Attachment.objects.filter(pk=jfm_id).first()
    if attachment is None or not attachment.file:
        raise ApplyError(f"Anhang {jfm_id} existiert nicht oder hat keine Datei.")
    if attachment_owner(job, attachment) is None:
        raise ApplyError(f"Anhang {jfm_id} gehört zu keinem abgeglichenen Objekt.")
    with attachment.file.open("rb") as stream:
        data = stream.read()
    sha1 = hashlib.sha1(data).hexdigest()
    if attachment.sha1 != sha1:  # Altbestand ohne Hash oder Datei außerhalb des Modells ersetzt
        Attachment.objects.filter(pk=attachment.pk).update(sha1=sha1)
    return {
        "jfm_id": attachment.pk,
        "name": attachment.name,
        "mime": attachment.mime_type or "application/octet-stream",
        "sha1": sha1,
        "content": base64.b64encode(data).decode("ascii"),
    }


MIRROR_TYPES = (ObjectType.QUALIFICATION_TYPE, ObjectType.QUALIFICATION, ObjectType.ATTACHMENT)


def delete_mirror(job, object_type, external_id):
    """In MPF gelöscht: Prüfung/Anhang im JF Manager entfernen; Prüfarten bleiben (Historie)."""
    with sync_origin(job.pk), transaction.atomic():
        binding = find_binding(job, object_type, external_id)
        if binding is None:
            return {"status": "unknown"}
        obj = binding.content_object
        if object_type == ObjectType.QUALIFICATION_TYPE or obj is None:
            binding.is_deleted_in_source = True
            binding.save(update_fields=["is_deleted_in_source", "updated_at"])
            return {"status": "ignored"}
        if isinstance(obj, Attachment) and obj.file:
            obj.file.delete(save=False)
        obj.delete()  # Qualification: Anhänge hängen per GenericRelation mit dran
        binding.delete()
        return {"status": "deleted"}
