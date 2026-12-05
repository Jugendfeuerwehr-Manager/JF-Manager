from django.db import migrations

# Die Gerätegruppen von MP-FEUER als Startwerte; Namen sind im JF Manager änderbar.
GROUPS = [
    ("KLD", "Schutzkleidung", "psa", 10),
    ("GAS", "Atemschutz", "device", 20),
    ("GSO", "Sonstige Geräte", "device", 30),
    ("GSL", "Schläuche", "device", 40),
    ("GEL", "Elektrische Geräte", "device", 50),
    ("GFU", "Funkgeräte", "device", 60),
    ("FZG", "Fahrzeuge", "vehicle", 70),
]


def create_groups(apps, schema_editor):
    EquipmentGroup = apps.get_model("equipment", "EquipmentGroup")
    for code, name, kind, order in GROUPS:
        EquipmentGroup.objects.get_or_create(code=code, defaults={"name": name, "kind": kind, "sort_order": order})


class Migration(migrations.Migration):
    dependencies = [("equipment", "0001_initial")]

    operations = [migrations.RunPython(create_groups, migrations.RunPython.noop)]
