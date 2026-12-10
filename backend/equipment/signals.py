"""Lagerplätze sind die Lagerorte der Inventarverwaltung: Umbenennen/Verschieben dort zieht die Stücke nach."""

from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver


def relabel_assets():
    """Standort-Text aller verknüpften Stücke an die aktuelle Bezeichnung ihres Lagerorts angleichen.

    Einzeln gespeichert, damit der Abgleich jedes geänderte Stück nach MPF schreibt.
    """
    from equipment import locations
    from equipment.models import Asset

    locations.invalidate()
    labels = locations.labels()
    for asset in Asset.objects.filter(storage_location__isnull=False):
        label = labels.get(asset.storage_location_id)
        if label and asset.location != label:
            asset.location = label
            asset.save(update_fields=["location", "updated_at"])
    # Stücke, deren Standort-Text jetzt zu einem Lagerort passt (z. B. aus MPF), verknüpfen; Text bleibt gleich
    for asset in Asset.objects.filter(storage_location__isnull=True).exclude(location=""):
        location_id = locations.match(asset.location)
        if location_id:
            Asset.objects.filter(pk=asset.pk).update(storage_location_id=location_id)


@receiver(post_save, sender="inventory.StorageLocation")
def follow_inventory_location(sender, instance, raw=False, **kwargs):
    if raw:
        return
    relabel_assets()  # auch Unterorte (Pfad) und Namensdopplungen ändern sich mit


@receiver(post_delete, sender="inventory.StorageLocation")
def forget_inventory_location(sender, instance, **kwargs):
    from equipment import locations

    locations.invalidate()  # Stücke behalten ihren Standort-Text (in MPF unverändert)
