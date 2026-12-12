"""Personenbezogene Nachweise im JF Manager pflegen und nach MPF zurückschreiben.

* ``Qualification`` (Lehrgänge ``PER_LEHRG``, Leistungsabzeichen/Wettkämpfe ``PER_WETTK``, Prüfungen ``PER_PRUEF``):
  zurückgeschrieben wird, wenn das Mitglied verknüpft ist und der Typ aus einem MPF-Katalog stammt; die Herkunft
  des Typs (``PAR_LEHRG``/``PAR_WETTK``/``PAR_PRUEF``) bestimmt die Zieltabelle.
* ``members.Event`` mit einem Werdegang-Typ (Dienstgrad, Dienststellung, Funktion, Ehrung, Sonstiges) → ``<P>_HIST``.

Neue Einträge legt der Connector in MPF an und verknüpft sie danach (``bind``); Löschen im JF Manager löscht die
Zeile in MPF, aber nur, wenn gezielt der Eintrag gelöscht wurde (nicht, wenn das Mitglied mit entfernt wird).
"""

from django.contrib.contenttypes.models import ContentType

from external_sync.models import SyncBinding
from members.models import Event, Member
from qualifications.models import QualificationType

ObjectType = SyncBinding.ObjectType

# Kategorien in MPF (PAR_VORGABE der Personenhistorie); weitere Typen werden übernommen, sobald ein Eintrag
# mit diesem Typ aus MPF kommt.
HISTORY_KINDS = {"dienstgrad", "dienststellung", "funktion", "ehrung", "sonstiges", "werdegang"}
TYPE_PREFIXES = ("PAR_LEHRG:", "LEHRG_NAME:", "PAR_WETTK:", "WETTK_NAME:", "PAR_PRUEF:", "PRUEF_KURZ:")


def _external(job, model, object_type, obj_id):
    return (
        job.bindings.filter(
            object_type=object_type, content_type=ContentType.objects.get_for_model(model), object_id=obj_id
        )
        .values_list("external_id", flat=True)
        .first()
        or ""
    )


def member_external_id(job, member_id):
    return _external(job, Member, ObjectType.MEMBER, member_id) if member_id else ""


def type_external_id(job, type_id):
    return _external(job, QualificationType, ObjectType.QUALIFICATION_TYPE, type_id) if type_id else ""


def qualification_in_scope(job, qualification):
    """Nur Nachweise verknüpfter Mitglieder mit einem Typ aus einem MPF-Katalog."""
    return bool(member_external_id(job, qualification.member_id)) and type_external_id(
        job, qualification.type_id
    ).startswith(TYPE_PREFIXES)


# Katalog je Art des Nachweistyps (MPF-Tabelle); „Sonstige“ gibt es in MPF nicht.
CATALOG_BY_CATEGORY = {"course": "PAR_LEHRG", "award": "PAR_WETTK", "exam": "PAR_PRUEF"}
CATALOG_PREFIXES = ("PAR_LEHRG:", "PAR_WETTK:", "PAR_PRUEF:")


def qualification_type_in_scope(job, qualification_type):
    """Nachweistyp → MPF-Katalog: verknüpfte Katalogeinträge immer, neue Typen mit passender Art.

    Typen, die nur aus Freitext in MPF entstanden sind (``LEHRG_NAME:`` …), haben dort keinen Katalogeintrag
    und bleiben außen vor.
    """
    external_id = type_external_id(job, qualification_type.pk)
    if external_id:
        return external_id.startswith(CATALOG_PREFIXES)
    return qualification_type.category in CATALOG_BY_CATEGORY


def serialize_qualification_type(qualification_type, job):
    external_id = type_external_id(job, qualification_type.pk) if job else ""
    catalog = external_id.split(":", 1)[0] if external_id else CATALOG_BY_CATEGORY.get(qualification_type.category, "")
    return {
        "jfm_id": qualification_type.pk,
        "updated_at": None,
        "fields": {
            "catalog": catalog,
            "name": qualification_type.name,
            "short_name": qualification_type.short_name,
            "validity_months": qualification_type.validity_period if qualification_type.expires else None,
        },
    }


def is_history_type(job, event_type):
    if event_type is None:
        return False
    if event_type.name.strip().casefold() in HISTORY_KINDS:
        return True
    event_ids = Event.objects.filter(type=event_type).values_list("id", flat=True)
    return job.bindings.filter(
        object_type=ObjectType.MEMBER_EVENT,
        content_type=ContentType.objects.get_for_model(Event),
        object_id__in=list(event_ids[:500]),
    ).exists()


def event_in_scope(job, event):
    return bool(member_external_id(job, event.member_id)) and is_history_type(job, event.type)


def _iso(value):
    return value.isoformat() if value else None


def serialize_qualification(qualification, job):
    return {
        "jfm_id": qualification.pk,
        "updated_at": _iso(getattr(qualification, "created_at", None)),
        "fields": {
            "member_external_id": member_external_id(job, qualification.member_id) if job else "",
            "type_external_id": type_external_id(job, qualification.type_id) if job else "",
            "type_name": qualification.type.name if qualification.type_id else "",
            "date_acquired": _iso(qualification.date_acquired),
            "date_expires": _iso(qualification.date_expires),
            "passed": qualification.passed,
            "issued_by": qualification.issued_by or "",
            "note": qualification.note or "",
        },
    }


def serialize_event(event, job):
    return {
        "jfm_id": event.pk,
        "updated_at": _iso(event.created_at),
        "fields": {
            "member_external_id": member_external_id(job, event.member_id) if job else "",
            "kind": event.type.name if event.type_id else "",
            "title": event.title or "",
            "date": _iso(event.datetime),
            "end_date": _iso(event.end_date),
            "notes": event.notes or "",
        },
    }
