"""Lagerplätze = Lagerorte der Inventarverwaltung: eigenes Modell ``StorageRoom`` entfällt.

Vorhandene Lagerplätze werden zu Lagerorten (verknüpfte bleiben, was sie sind; eigene werden im Inventar angelegt),
die Stücke mit diesem Standort-Text werden verknüpft.
"""

import django.db.models.deletion
from django.db import migrations, models


def rooms_to_locations(apps, schema_editor):
    StorageRoom = apps.get_model("equipment", "StorageRoom")
    StorageLocation = apps.get_model("inventory", "StorageLocation")
    Asset = apps.get_model("equipment", "Asset")
    for room in StorageRoom.objects.all():
        location = room.inventory_location or StorageLocation.objects.create(name=room.name)
        Asset.objects.filter(location=room.name).update(storage_location=location)


class Migration(migrations.Migration):
    dependencies = [
        ("equipment", "0014_asset_sets"),
        ("inventory", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="asset",
            name="storage_location",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="equipment_assets",
                to="inventory.storagelocation",
                verbose_name="Lagerplatz",
            ),
        ),
        migrations.RunPython(rooms_to_locations, migrations.RunPython.noop),
        migrations.DeleteModel(name="StorageRoom"),
    ]
