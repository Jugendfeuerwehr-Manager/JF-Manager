"""Offene Prüfaufträge: Frist und letzte bestandene Prüfung nachtragen, damit sie nicht fälschlich als erledigt gelten."""

from django.db import migrations


def backfill(apps, schema_editor):
    WorkOrder = apps.get_model("equipment", "WorkOrder")
    InspectionSchedule = apps.get_model("equipment", "InspectionSchedule")
    for order in WorkOrder.objects.filter(source="due", closed_at__isnull=True).iterator():
        schedule = InspectionSchedule.objects.filter(
            asset_id=order.asset_id, code__iexact=order.inspection_code
        ).first()
        order.due_date = schedule.due_date if schedule else order.planned_for
        # Eine Prüfung ab dem Anlegetag des Auftrags erledigt ihn: Feld bleibt leer, der Abgleich schließt ihn
        if schedule and schedule.last_date and schedule.last_date < order.created_at.date():
            order.last_passed_on = schedule.last_date
        order.save(update_fields=["due_date", "last_passed_on"])


class Migration(migrations.Migration):
    dependencies = [("equipment", "0022_workorder_due_date")]

    operations = [migrations.RunPython(backfill, migrations.RunPython.noop)]
