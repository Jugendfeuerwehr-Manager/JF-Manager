"""Lagerplätze folgen den Lagerorten der Inventarverwaltung (eine Pflegestelle statt zwei)."""

from django.db.models.signals import post_save
from django.dispatch import receiver


def room_name_for(location, exclude_pk=None):
    """Name des Lagerplatzes (höchstens 30 Zeichen wie <G>_STANDORT in MPF): Pfad, sonst nur der Name."""
    from equipment.models import StorageRoom

    path = location.get_full_path().replace(" > ", " / ")
    base = path if len(path) <= 30 else location.name[:30]
    name, n = base, 2
    others = StorageRoom.objects.exclude(pk=exclude_pk) if exclude_pk else StorageRoom.objects.all()
    while others.filter(name__iexact=name).exists():
        suffix = f" ({n})"
        name = f"{base[: 30 - len(suffix)]}{suffix}"
        n += 1
    return name


def rename_room(room, new_name):
    """Lagerplatz umbenennen und den Standort aller seiner Stücke mitziehen (einzeln gespeichert → MPF)."""
    from equipment.models import Asset

    old = room.name
    if new_name == old:
        return
    room.name = new_name
    room.save(update_fields=["name"])
    for asset in Asset.objects.filter(location=old):
        asset.location = new_name
        asset.save(update_fields=["location", "updated_at"])


@receiver(post_save, sender="inventory.StorageLocation")
def follow_inventory_location(sender, instance, **kwargs):
    from equipment.models import StorageRoom

    room = StorageRoom.objects.filter(inventory_location=instance).first()
    if room is not None:
        rename_room(room, room_name_for(instance, exclude_pk=room.pk))
    for child in instance.children.all():  # Pfad der Unterorte ändert sich mit, auch ohne eigenen Lagerplatz
        follow_inventory_location(sender, child)
