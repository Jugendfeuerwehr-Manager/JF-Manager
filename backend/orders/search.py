"""Search provider for orders."""

from orders.api.viewsets.order import OrderViewSet
from search.formats import day, excerpt, joined
from search.providers import SearchField, SearchProvider, action, register


@register
class OrderSearch(SearchProvider):
    kind = "order"
    module = "orders"
    label = "Bestellungen"
    icon = "pi pi-shopping-cart"
    viewset = OrderViewSet
    # Everybody who sees an order sees whom it is for. Not a title field: the member comes first.
    fields = (
        SearchField("member__lastname", person=True),
        SearchField("member__name", person=True),
        SearchField("notes"),
        SearchField("items__item__name", many=True),
    )

    def ordering(self):
        return ["-order_date"]

    def with_related(self, queryset):
        return queryset.select_related("member").prefetch_related("items__item", "items__status")

    def title(self, order):
        return f"Bestellung für {order.member.get_full_name()}"

    def subtitle(self, order, access):
        count = len(order.items.all())
        return joined(day(order.order_date), f"{count} Position" if count == 1 else f"{count} Positionen")

    def target(self, order):
        return f"/orders/{order.pk}"

    @staticmethod
    def _line(line):
        size = f" ({line.size})" if line.size else ""
        return f"{line.quantity} × {line.item.name}{size}: {line.status.name}"

    def facts(self, order, access):
        return [
            ("Bestellt am", day(order.order_date)),
            ("Artikel", "\n".join(self._line(line) for line in order.items.all())),
            ("Bemerkungen", excerpt(order.notes)),
        ]

    def actions(self, order, access):
        actions = []
        if access.visible_ids("member", [order.member_id]):
            actions.append(action("member", "Mitglied öffnen", "pi pi-user", to=f"/members/{order.member_id}"))
        if access.has_right("orders.can_manage_orders", self.department_ids(order)):
            actions.append(action("edit", "Bearbeiten", "pi pi-pencil", to=f"/orders/{order.pk}/edit"))
        return actions
