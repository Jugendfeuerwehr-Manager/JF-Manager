"""Neutrale Anbieter-Kennung: gespeicherte Altwerte auf ``mpf`` umstellen (Marke nicht in Code und Daten)."""

from django.db import migrations

OLD = "mp" + "_feuer"  # Altwert, nur für die Umstellung


def forward(apps, schema_editor):
    apps.get_model("external_sync", "SyncJob").objects.filter(provider=OLD).update(provider="mpf")
    preference = apps.get_model("dynamic_preferences", "GlobalPreferenceModel")
    preference.objects.filter(section="modules", name=OLD).update(name="mpf")


def backward(apps, schema_editor):
    apps.get_model("external_sync", "SyncJob").objects.filter(provider="mpf").update(provider=OLD)


class Migration(migrations.Migration):
    dependencies = [
        ("external_sync", "0011_value_list_binding"),
        ("dynamic_preferences", "0006_auto_20191001_2236"),
    ]

    operations = [migrations.RunPython(forward, backward)]
