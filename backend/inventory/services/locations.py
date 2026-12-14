"""Owner and sharing of storage locations, passed on to sublocations."""

from django.db import transaction

from inventory.models import StorageLocation


def inherit_parent_sharing(location: StorageLocation) -> None:
    """A new sublocation without its own sharing is shared like its parent."""
    if location.is_member or location.parent_id is None:
        return
    if location.department_id != location.parent.department_id:
        return
    location.shared_with.set(location.parent.shared_with.all())


@transaction.atomic
def update_location(serializer) -> StorageLocation:
    """Save a location and move its sublocations along to the new owner and sharing.

    Only sublocations that had the same owner as the location follow it, so a
    shelf follows its room while a sublocation of another owner stays as it is.
    """
    instance = serializer.instance
    previous_department_id = instance.department_id
    previous_shared = set(instance.shared_with.values_list("pk", flat=True))

    location = serializer.save()

    shared = set(location.shared_with.values_list("pk", flat=True))
    if location.department_id == previous_department_id and shared == previous_shared:
        return location
    for child in location.get_children_recursive():
        if child.is_member or child.department_id != previous_department_id:
            continue
        if child.department_id != location.department_id:
            child.department_id = location.department_id
            child.save(update_fields=["department"])
        child.shared_with.set(shared)
    return location
