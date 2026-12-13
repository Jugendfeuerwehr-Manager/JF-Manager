"""Einweisungen aus dem JF Manager → MPF (``EIW_STAMM`` mit ``EIW_PERS`` und ``EIW_MAT``).

Nur JF Manager → MPF (in MPF waren beim PoC keine Einweisungen erfasst). Die Einweisung geht als Ganzes: Kopf,
Teilnehmende mit Rückmeldung, behandelte Geräte. Teilnehmende und Geräte ohne MPF-Gegenstück werden ausgelassen.
"""

from django.contrib.contenttypes.models import ContentType

from equipment.models import Asset
from external_sync.models import SyncBinding
from members.models import Member

ObjectType = SyncBinding.ObjectType


def _external_map(job, object_type, model, ids):
    if job is None or not ids:
        return {}
    return dict(
        job.bindings.filter(
            object_type=object_type, content_type=ContentType.objects.get_for_model(model), object_id__in=ids
        ).values_list("object_id", "external_id")
    )


def briefing_in_scope(job, briefing):
    from departments.models import Department

    return bool(_external_map(job, ObjectType.DEPARTMENT, Department, [briefing.department_id]))


def serialize_briefing(briefing, job):
    from departments.models import Department

    participants = list(briefing.participants.select_related("member"))
    members = _external_map(job, ObjectType.MEMBER, Member, [p.member_id for p in participants])
    materials = list(briefing.materials.all())
    assets = _external_map(job, ObjectType.ASSET, Asset, [m.asset_id for m in materials])
    department = _external_map(job, ObjectType.DEPARTMENT, Department, [briefing.department_id]).get(
        briefing.department_id, ""
    )

    def iso(value):
        return value.isoformat() if value else None

    return {
        "jfm_id": briefing.pk,
        "updated_at": iso(briefing.updated_at),
        "fields": {
            "department_external_id": department.split(":", 1)[1] if ":" in department else "",
            "number": briefing.number,
            "title": briefing.title,
            "kind": briefing.kind,
            "topic": briefing.topic,
            "starts_at": iso(briefing.starts_at),
            "ends_at": iso(briefing.ends_at),
            "repeat_on": iso(briefing.repeat_on),
            "leader": briefing.leader,
            "place": briefing.place,
            "report": briefing.report,
            "participants": [
                {
                    "member_external_id": members[p.member_id],
                    "attended": p.attended,
                    "answer": p.answer,
                    "answer_text": p.answer_text,
                    "answered_at": iso(p.answered_at),
                }
                for p in participants
                if p.member_id in members
            ],
            "materials": [assets[m.asset_id] for m in materials if m.asset_id in assets],
        },
    }
