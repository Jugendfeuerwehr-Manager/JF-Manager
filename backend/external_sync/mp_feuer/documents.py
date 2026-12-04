"""Prüfungen und Dokumente aus MP-FEUER (PoC: nur lesend MP-FEUER → JF Manager).

PAR_PRUEF → QualificationType, PER_PRUEF → Qualification (Bestanden-Flag → ``passed``), PER_DOKU + DMS-Datei →
Attachment an der Qualification bzw. am Mitglied. Diese Objekte sind Spiegel der MP-FEUER-Daten: der Connector
überschreibt sie bei jeder Änderung in MP-FEUER, Änderungen im JF Manager laufen (noch) nicht zurück.
"""

import base64
import binascii
import hashlib

from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError as DrfValidationError

from external_sync.models import SyncBinding
from members.models import Attachment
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
    if owner_type not in (ObjectType.QUALIFICATION, ObjectType.MEMBER):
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


MIRROR_TYPES = (ObjectType.QUALIFICATION_TYPE, ObjectType.QUALIFICATION, ObjectType.ATTACHMENT)


def delete_mirror(job, object_type, external_id):
    """In MP-FEUER gelöscht: Prüfung/Anhang im JF Manager entfernen; Prüfarten bleiben (Historie)."""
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
