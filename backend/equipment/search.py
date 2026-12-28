"""Search providers for equipment, sets and workshops."""

from equipment.api.sets import SetViewSet
from equipment.api.viewsets import AssetViewSet
from equipment.api.workshops import WorkshopViewSet
from equipment.models import Asset, AssetSet, Workshop
from search.formats import day, excerpt, joined
from search.providers import SearchField, SearchProvider, action, register


@register
class AssetSearch(SearchProvider):
    """Retired pieces are missing, as in the stock list."""

    kind = "asset"
    module = "equipment"
    optional_module = "equipment"
    label = "Geräte & PSA"
    icon = "pi pi-shield"
    viewset = AssetViewSet
    model = Asset
    fields = (
        SearchField("name", title=True),
        SearchField("number", code=True),
        SearchField("number", code=True, prefix="group__code"),
        SearchField("barcode", code=True),
        SearchField("barcode2", code=True),
        SearchField("inventory_number", code=True),
        SearchField("serial_number", code=True),
        SearchField("plate", code=True),
        SearchField("model"),
        SearchField("category"),
        SearchField("manufacturer"),
    )

    def ordering(self):
        return ["name", "number"]

    def with_related(self, queryset):
        return queryset.select_related("group", "vehicle", "member").prefetch_related("schedules")

    @staticmethod
    def _number(asset):
        return f"{asset.group.code}-{asset.number}" if asset.number else ""

    def title(self, asset):
        return asset.name

    def subtitle(self, asset, access):
        state = "" if asset.status == Asset.Status.READY else asset.get_status_display()
        return joined(asset.plate or self._number(asset), asset.model, asset.size, state)

    def target(self, asset):
        if asset.is_vehicle:
            return f"/geraete/fahrzeuge?id={asset.pk}"
        return f"/geraete/bestand?asset={asset.pk}"

    def _place(self, asset, access):
        if asset.member_id and not access.visible_ids("member", [asset.member_id]):
            return "ausgegeben"
        return asset.place_label

    def facts(self, asset, access):
        due = min((schedule.due_date for schedule in asset.schedules.all()), default=None)
        return [
            ("Nummer", self._number(asset)),
            ("Gruppe", asset.group.name),
            ("Status", asset.get_status_display()),
            ("Wo", self._place(asset, access)),
            ("Hersteller", asset.manufacturer),
            ("Seriennummer", asset.serial_number),
            ("Nächste Prüfung", day(due)),
        ]

    def actions(self, asset, access):
        actions = []
        if asset.vehicle_id and access.visible_ids("asset", [asset.vehicle_id]):
            to = f"/geraete/fahrzeuge?id={asset.vehicle_id}"
            actions.append(action("vehicle", "Fahrzeug öffnen", "pi pi-truck", to=to))
        if asset.member_id and access.visible_ids("member", [asset.member_id]):
            actions.append(action("member", "Mitglied öffnen", "pi pi-user", to=f"/members/{asset.member_id}"))
        return actions


class _SharedEquipmentSearch(SearchProvider):
    """Records without a department; their list follows the right to see equipment."""

    module = "equipment"
    optional_module = "equipment"
    view_right = "equipment.view_asset"

    def department_ids(self, record):
        return []

    def title(self, record):
        return record.name


@register
class AssetSetSearch(_SharedEquipmentSearch):
    kind = "asset_set"
    label = "Sets"
    icon = "pi pi-link"
    viewset = SetViewSet
    model = AssetSet
    fields = (SearchField("name", title=True), SearchField("barcode", code=True))

    def subtitle(self, record, access):
        return record.barcode

    def target(self, record):
        return f"/geraete/sets?set={record.pk}"

    def facts(self, record, access):
        # Pieces of other departments stay unnamed, as in the module.
        pieces = access.visible_ids("asset", record.members.values_list("pk", flat=True))
        names = Asset.objects.filter(pk__in=pieces).order_by("name", "number").values_list("name", flat=True)
        return [("Barcode", record.barcode), ("Stücke", "\n".join(names))]


@register
class WorkshopSearch(_SharedEquipmentSearch):
    kind = "workshop"
    label = "Werkstätten"
    icon = "pi pi-wrench"
    viewset = WorkshopViewSet
    model = Workshop
    fields = (SearchField("name", title=True), SearchField("description"))

    def subtitle(self, workshop, access):
        return workshop.description

    def target(self, workshop):
        return f"/werkstaetten/{workshop.pk}"

    def facts(self, workshop, access):
        return [("Beschreibung", excerpt(workshop.description))]
