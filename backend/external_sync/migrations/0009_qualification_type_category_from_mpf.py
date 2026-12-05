"""Art der aus MP-FEUER übernommenen Qualifikationstypen aus ihrer Herkunft ableiten (Katalog PAR_LEHRG/PAR_WETTK/PAR_PRUEF)."""

from django.db import migrations

CATEGORY_BY_PREFIX = {
    "PAR_LEHRG:": "course",
    "LEHRG_NAME:": "course",
    "PAR_WETTK:": "award",
    "WETTK_NAME:": "award",
    "PAR_PRUEF:": "exam",
    "PRUEF_KURZ:": "exam",
}


def forwards(apps, schema_editor):
    SyncBinding = apps.get_model("external_sync", "SyncBinding")
    QualificationType = apps.get_model("qualifications", "QualificationType")
    for binding in SyncBinding.objects.filter(object_type="qualification_type"):
        for prefix, category in CATEGORY_BY_PREFIX.items():
            if binding.external_id.startswith(prefix):
                QualificationType.objects.filter(pk=binding.object_id, category="other").update(category=category)
                break


class Migration(migrations.Migration):
    dependencies = [
        ("external_sync", "0008_member_event_object_type"),
        ("qualifications", "0006_qualificationtype_category"),
    ]

    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
