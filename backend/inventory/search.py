"""Search provider for inventory articles and their sizes."""

from inventory.api.item_viewsets import ItemViewSet
from inventory.services.availability import stock_availability
from search.providers import SearchField, SearchProvider, action, register


@register
class ItemSearch(SearchProvider):
    kind = "item"
    module = "inventory"
    label = "Inventar"
    icon = "pi pi-box"
    viewset = ItemViewSet
    fields = (
        SearchField("name", title=True),
        SearchField("category__name"),
        SearchField("identifier1", code=True),
        SearchField("identifier2", code=True),
        SearchField("variants__sku", code=True, many=True),
    )

    def with_related(self, queryset):
        return queryset.select_related("category").prefetch_related("variants")

    def _sizes(self, item):
        values = (
            " / ".join(str(v) for v in (variant.variant_attributes or {}).values()) for variant in item.variants.all()
        )
        return [value for value in values if value]

    def subtitle(self, item, access):
        sizes = len(self._sizes(item))
        parts = [
            item.category.name if item.category else "",
            f"{sizes} {'Größe' if sizes == 1 else 'Größen'}" if sizes else "",
            item.identifier1 or item.identifier2,
        ]
        return " · ".join(part for part in parts if part)

    def target(self, item):
        return f"/inventory?tab=items&item={item.pk}"

    def _may_view_stock(self, item, access):
        if item.department_id is None:
            return access.has_right_somewhere("inventory.view_stock")
        return access.has_right("inventory.view_stock", [item.department_id])

    def facts(self, item, access):
        facts = [
            ("Kategorie", item.category.name if item.category else ""),
            ("Inventarnummer", item.identifier1),
            ("Barcode", item.identifier2),
            ("Größen", ", ".join(self._sizes(item))),
        ]
        if self._may_view_stock(item, access):
            rows = stock_availability(access.user, [item.pk])["results"]
            facts.insert(0, ("Verfügbar", f"{sum(row['available'] for row in rows)} {item.base_unit}"))
            facts.insert(1, ("Ausgegeben", f"{sum(row['issued'] for row in rows)} {item.base_unit}"))
        return facts

    def actions(self, item, access):
        permission = "inventory.add_transaction"
        # Central articles may be handed out by every department with the booking right.
        may_lend = (
            access.has_right_somewhere(permission)
            if item.department_id is None
            else access.has_right(permission, [item.department_id])
        )
        actions = []
        if may_lend:
            target = f"/inventory?tab=lending&item={item.pk}"
            actions.append(action("lend", "Ausgeben", "pi pi-user-plus", to=target))
        return actions
