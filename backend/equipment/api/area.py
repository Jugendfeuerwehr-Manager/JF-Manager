"""Bereich Geräte & PSA: Übersicht (Arbeitsvorrat, Gerätegruppen, Fahrzeuge, zuletzt geändert) und Fahrzeugliste.

Alle Zahlen beachten die Rechte je Abteilung und Gerätegruppe (``rights.filter_visible``).
"""

from datetime import date, timedelta

from django.db.models import Count, F, Max, Q
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from equipment.api import permissions as rights
from equipment.inspections import AFTER_USE_CODE
from equipment.models import Asset, AssetInspection, EquipmentGroup, InspectionSchedule
from equipment.workshops import open_missing

ACTIVE = ~Q(status=Asset.Status.RETIRED)
STALE_DAYS = 30


def retire_due(qs, today):
    """Aussonderung fällig: Datum erreicht oder Wäschen ausgeschöpft."""
    return qs.filter(ACTIVE).filter(
        Q(retire_by__lte=today) | Q(max_washes__isnull=False, wash_count__gte=F("max_washes"))
    )


class OverviewView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        today = date.today()
        if not rights.may_view(user):
            return Response({"todos": [], "groups": [], "vehicles": [], "recent": [], "total": 0})
        assets = rights.filter_visible(Asset.objects.all(), user)
        active = assets.filter(ACTIVE)
        schedules = rights.filter_visible(InspectionSchedule.objects.all(), user, prefix="asset__").filter(
            asset__in=active
        )
        can_see_dues = rights.may_view(user, rights.VIEW_INSPECTIONS)

        broken = active.filter(status__in=[Asset.Status.DEFECT, Asset.Status.WORKSHOP])
        todos = [
            {
                "key": "overdue",
                "count": schedules.filter(due_date__lt=today).count() if can_see_dues else None,
                "hint_count": schedules.filter(due_date__lt=today, asset__group__code="GAS").count()
                if can_see_dues
                else None,
            },
            {
                "key": "7",
                "count": schedules.filter(due_date__gte=today, due_date__lte=today + timedelta(days=7)).count()
                if can_see_dues
                else None,
            },
            {
                "key": "after_use",  # used at an operation, not checked yet
                "count": schedules.filter(code=AFTER_USE_CODE).count() if can_see_dues else None,
            },
            {
                "key": "broken",
                "count": broken.count(),
                "hint_count": broken.filter(updated_at__date__lt=today - timedelta(days=STALE_DAYS)).count(),
            },
            {"key": "retire", "count": retire_due(assets, today).count()},
        ]

        by_group = {
            row["group_id"]: row
            for row in active.values("group_id").annotate(
                total=Count("pk"),
                defect=Count("pk", filter=Q(status=Asset.Status.DEFECT)),
                workshop=Count("pk", filter=Q(status=Asset.Status.WORKSHOP)),
            )
        }
        due_by_group = {}
        if can_see_dues:
            for row in schedules.values("asset__group_id").annotate(
                overdue=Count("pk", filter=Q(due_date__lt=today)),
                due30=Count("pk", filter=Q(due_date__gte=today, due_date__lte=today + timedelta(days=30))),
            ):
                due_by_group[row["asset__group_id"]] = row
        groups = []
        for group in EquipmentGroup.objects.all():
            counts = by_group.get(group.pk)
            if not counts:
                continue
            due = due_by_group.get(group.pk, {})
            groups.append(
                {
                    "code": group.code,
                    "name": group.name,
                    "kind": group.kind,
                    "kind_display": group.get_kind_display(),
                    "total": counts["total"],
                    "defect": counts["defect"],
                    "workshop": counts["workshop"],
                    "overdue": due.get("overdue"),
                    "due30": due.get("due30"),
                }
            )

        recent = []
        if can_see_dues:
            for inspection in (
                rights.filter_visible(AssetInspection.objects.all(), user, prefix="asset__")
                .exclude(result=AssetInspection.Result.PLANNED)
                .select_related("asset")
                .order_by("-created_at")[:6]
            ):
                recent.append(
                    {
                        "at": inspection.created_at,
                        "kind": "inspection",
                        "result": inspection.result,
                        "asset": {"id": inspection.asset_id, "name": str(inspection.asset)},
                        "text": f"{inspection.title or inspection.code}: {inspection.get_result_display()}",
                        "by": inspection.performed_by,
                    }
                )
        for asset in assets.order_by("-created_at")[:4]:
            recent.append(
                {
                    "at": asset.created_at,
                    "kind": "created",
                    "asset": {"id": asset.pk, "name": str(asset)},
                    "text": "neu angelegt",
                    "by": "",
                }
            )
        for asset in assets.filter(status=Asset.Status.RETIRED, retired_at__isnull=False).order_by("-retired_at")[:3]:
            recent.append(
                {
                    "at": asset.retired_at,
                    "kind": "retired",
                    "asset": {"id": asset.pk, "name": str(asset)},
                    "text": "ausgesondert" + (f" · {asset.retired_reason}" if asset.retired_reason else ""),
                    "by": "",
                }
            )
        recent.sort(key=lambda item: str(item["at"]), reverse=True)

        return Response(
            {
                "today": today,
                "total": active.count(),
                "can_see_dues": can_see_dues,
                "todos": todos,
                "groups": groups,
                "vehicles": vehicle_rows(user, today, limit=6),
                "recent": recent[:8],
            }
        )


def vehicle_rows(user, today, limit=None):
    """Fahrzeuge mit verladenen Stücken und Fälligkeiten (des Fahrzeugs und der Beladung)."""
    vehicles = (
        rights.filter_visible(Asset.objects.filter(group__kind=EquipmentGroup.Kind.VEHICLE), user)
        .filter(ACTIVE)
        .annotate(loaded=Count("loaded_assets", filter=~Q(loaded_assets__status=Asset.Status.RETIRED)))
        .order_by("number", "name")
    )
    if limit:
        vehicles = vehicles[:limit]
    vehicles = list(vehicles)
    ids = [vehicle.pk for vehicle in vehicles]
    due = {}
    for row in (
        InspectionSchedule.objects.filter(Q(asset_id__in=ids) | Q(asset__vehicle_id__in=ids))
        .exclude(asset__status=Asset.Status.RETIRED)
        .values("asset_id", "asset__vehicle_id", "due_date")
    ):
        vehicle_id = row["asset__vehicle_id"] if row["asset__vehicle_id"] in ids else row["asset_id"]
        entry = due.setdefault(vehicle_id, {"overdue": 0, "due30": 0})
        if row["due_date"] < today:
            entry["overdue"] += 1
        elif row["due_date"] <= today + timedelta(days=30):
            entry["due30"] += 1
    last_check = dict(
        AssetInspection.objects.filter(asset_id__in=ids, code="BELADUNG")
        .values("asset_id")
        .annotate(last=Max("date"))
        .values_list("asset_id", "last")
    )
    gaps = _load_gaps(user, ids)
    return [
        {
            "id": vehicle.pk,
            "name": vehicle.name,
            "number": vehicle.number,
            "plate": vehicle.plate,
            "model": vehicle.model,
            "status": vehicle.status,
            "status_display": vehicle.get_status_display(),
            "loaded": vehicle.loaded,
            "overdue": due.get(vehicle.pk, {}).get("overdue", 0),
            "due30": due.get(vehicle.pk, {}).get("due30", 0),
            "last_load_check": last_check.get(vehicle.pk),
            **gaps.get(vehicle.pk, {"missing": [], "in_workshop": []}),
        }
        for vehicle in vehicles
    ]


def _load_gaps(user, vehicle_ids):
    """Was auf den Fahrzeugen gerade fehlt: vermisste Stücke und solche, die defekt oder in der Werkstatt sind."""
    gaps = {}

    def add(vehicle_id, kind, asset):
        entry = gaps.setdefault(vehicle_id, {"missing": [], "in_workshop": []})
        entry[kind].append({"id": asset.pk, "name": asset.name, "number": asset.number})

    lost = set()
    for item in rights.filter_visible(open_missing(vehicle_ids), user, prefix="asset__").select_related("asset"):
        lost.add(item.asset_id)
        add(item.vehicle_id, "missing", item.asset)
    away = (
        rights.filter_visible(Asset.objects.filter(vehicle_id__in=vehicle_ids), user)
        .filter(status__in=[Asset.Status.DEFECT, Asset.Status.WORKSHOP])
        .exclude(pk__in=lost)
    )
    for asset in away.order_by("name", "number"):
        add(asset.vehicle_id, "in_workshop", asset)
    return gaps


class VehicleListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not rights.may_view(request.user):
            return Response([])
        return Response(vehicle_rows(request.user, date.today()))
