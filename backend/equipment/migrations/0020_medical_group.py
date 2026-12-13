from django.db import migrations


def create_group(apps, schema_editor):
    """Gerätegruppe Medizinprodukte (MPF ``GMP``) als Startwert; Name im JF Manager änderbar."""
    EquipmentGroup = apps.get_model("equipment", "EquipmentGroup")
    EquipmentGroup.objects.get_or_create(
        code="GMP", defaults={"name": "Medizinprodukte", "kind": "device", "sort_order": 65}
    )


class Migration(migrations.Migration):
    dependencies = [("equipment", "0019_asset_log")]

    operations = [migrations.RunPython(create_group, migrations.RunPython.noop)]
