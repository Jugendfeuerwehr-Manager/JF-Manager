from django.db import migrations


def copy_group_to_groups(apps, schema_editor):
    """Every member keeps the one group it had, now as its only entry in ``groups``."""
    Member = apps.get_model("members", "Member")
    through = Member.groups.through
    rows = Member.objects.filter(group__isnull=False).values_list("pk", "group_id")
    through.objects.bulk_create(
        [through(member_id=pk, group_id=group_id) for pk, group_id in rows.iterator()],
        batch_size=1000,
        ignore_conflicts=True,
    )


def keep_first_group(apps, schema_editor):
    """Back to one group: the lowest group id of each member survives (others are lost)."""
    Member = apps.get_model("members", "Member")
    through = Member.groups.through
    first = {}
    for member_id, group_id in through.objects.order_by("member_id", "group_id").values_list("member_id", "group_id"):
        first.setdefault(member_id, group_id)
    for member_id, group_id in first.items():
        Member.objects.filter(pk=member_id).update(group_id=group_id)


class Migration(migrations.Migration):

    dependencies = [
        ('members', '0044_member_groups_and_policy'),
    ]

    operations = [migrations.RunPython(copy_group_to_groups, keep_first_group)]
