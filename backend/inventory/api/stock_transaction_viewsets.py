"""
ViewSets for Stock (read-only) and Transaction (full CRUD + discard statistics).
"""

from datetime import timedelta

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction as db_transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from inventory.models import Stock, StorageLocation, Transaction
from inventory.services.booking_idempotency import run_idempotent_booking
from inventory.services.returns import return_target
from jf_manager_backend.mixins import BasePermissionedViewSet
from members.models import Member
from orders.api.serializers.order import OrderCreateSerializer, OrderDetailSerializer
from orders.models import OrderableItem, OrderStatus
from orders.services.inventory_sync import sync_orderable_item

from .access import (
    can_issue_item_to_member,
    can_manage_department,
    filter_item_department_queryset_for_user,
    get_user_department_ids,
    is_location_allowed_for_item_department,
    is_org_wide_user,
    narrow_to_department_material,
)
from .serializers import BatchLoanSerializer, BatchReturnSerializer, StockSerializer, TransactionSerializer


class StockViewSet(BasePermissionedViewSet, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = Stock.objects.select_related(
        "item",
        "item_variant",
        "item_variant__parent_item",
        "location",
    )
    serializer_class = StockSerializer
    search_fields = ["item__name", "item_variant__parent_item__name", "location__name"]
    filterset_fields = ["item", "item_variant", "location"]

    def get_queryset(self):
        queryset = filter_item_department_queryset_for_user(
            super().get_queryset(), self.request.user, "inventory.view_stock"
        )
        # A stable order keeps pages complete: without it rows can repeat or go missing between pages.
        return narrow_to_department_material(queryset, self.request).order_by("id")


class TransactionViewSet(
    BasePermissionedViewSet,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    queryset = Transaction.objects.select_related(
        "item",
        "item_variant",
        "item_variant__parent_item",
        "source",
        "target",
        "user",
    )
    serializer_class = TransactionSerializer
    search_fields = ["item__name", "item_variant__parent_item__name", "source__name", "target__name", "note"]
    filterset_fields = [
        "transaction_type",
        "item",
        "item_variant",
        "item_variant__parent_item",
        "source",
        "target",
        "discard_reason",
    ]

    def get_queryset(self):
        queryset = super().get_queryset()
        action = {
            "GET": "view",
            "HEAD": "view",
            "OPTIONS": "view",
            "POST": "add",
            "PUT": "change",
            "PATCH": "change",
            "DELETE": "delete",
        }.get(self.request.method)
        if action is None:
            return queryset.none()
        queryset = filter_item_department_queryset_for_user(
            queryset, self.request.user, f"inventory.{action}_transaction"
        )
        if action != "view":
            return queryset
        return narrow_to_department_material(queryset, self.request).order_by("-date", "-id")

    def perform_create(self, serializer):
        serializer.save()  # user is injected in serializer.create

    def create(self, request, *args, **kwargs):
        return run_idempotent_booking(
            request,
            lambda: super(TransactionViewSet, self).create(request, *args, **kwargs),
            replay_allowed=lambda data: self.get_queryset().filter(pk=data.get("id")).exists(),
        )

    @action(detail=True, methods=["post"], url_path="reverse")
    def reverse(self, request, pk=None):
        """Correct a booked movement by posting one linked compensating movement."""
        original = self.get_object()
        item = original.item or original.item_variant.parent_item
        if not can_manage_department(request.user, item.department_id, "inventory.change_transaction"):
            raise PermissionDenied("Kein Recht zur Korrektur dieser Bestandsbewegung.")
        reason = request.data.get("reason")
        if not isinstance(reason, str) or not reason.strip():
            raise serializers.ValidationError({"reason": "Ein Korrekturgrund ist erforderlich."})

        with db_transaction.atomic():
            original = Transaction.objects.select_for_update().get(pk=original.pk)
            if original.reverses_id or Transaction.objects.filter(reverses=original).exists():
                return Response(
                    {"detail": "Diese Buchung ist bereits eine Gegenbuchung oder wurde korrigiert."}, status=409
                )

            if original.transaction_type == "ADJUST":
                kind, source, target = "ADJUST", original.target, original.source
            elif original.transaction_type == "IN":
                kind, source, target = "OUT", original.target, None
            elif original.transaction_type in ("OUT", "DISCARD"):
                kind, source, target = "IN", None, original.source
            else:
                kind, source, target = "MOVE", original.target, original.source
            if (kind == "IN" and target is None) or (kind not in ("IN", "ADJUST") and source is None):
                raise serializers.ValidationError({"detail": "Quell- oder Zielort der ursprünglichen Buchung fehlt."})
            if kind == "MOVE" and target is None:
                raise serializers.ValidationError({"detail": "Quellort der ursprünglichen Buchung fehlt."})
            if not is_org_wide_user(request.user) and any(
                location is not None and not is_location_allowed_for_item_department(location, item.department_id)
                for location in (source, target)
            ):
                raise PermissionDenied("Kein Recht für Quell- oder Zielort der Gegenbuchung.")

            correction = Transaction(
                transaction_type=kind,
                item=original.item,
                item_variant=original.item_variant,
                source=source,
                target=target,
                quantity=original.quantity,
                note=f"Gegenbuchung zu #{original.pk}: {reason.strip()}",
                user=request.user,
                reverses=original,
            )
            try:
                correction.save()
            except DjangoValidationError as exc:
                raise serializers.ValidationError({"detail": exc.messages}) from exc
        return Response(TransactionSerializer(correction).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["post"], url_path="batch-loan")
    def batch_loan(self, request):
        return run_idempotent_booking(
            request,
            lambda: self._batch_loan_impl(request),
            replay_allowed=lambda data: all(
                self.get_queryset().filter(pk=movement["id"]).exists() for movement in data.get("transactions", [])
            ),
        )

    def _batch_loan_impl(self, request):
        """Issue several already available items to one member atomically."""
        input_serializer = BatchLoanSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        data = input_serializer.validated_data

        member, denied = self._accessible_member(request, data["member"])
        if denied is not None:
            return denied

        with db_transaction.atomic():
            # Lock every candidate row up front in one stable order. Locking per
            # line let parallel batches with a different line order deadlock.
            candidates = Q()
            for line in data["items"]:
                line_filter = Q(item=line.get("item"), item_variant=line.get("item_variant"))
                if line.get("source"):
                    line_filter &= Q(location=line["source"])
                candidates |= line_filter
            list(
                Stock.objects.select_for_update()
                .filter(candidates, location__is_member=False)
                .order_by("pk")
                .values_list("pk", flat=True)
            )
            source_stocks = []
            missing_lines = []
            for line in data["items"]:
                inventory_item = line.get("item") or line["item_variant"].parent_item
                if not can_issue_item_to_member(request.user, inventory_item.department_id, member):
                    raise PermissionDenied("Kein Inventar-Ausgaberecht für diesen Artikel.")
                if (
                    line.get("source")
                    and not is_org_wide_user(request.user)
                    and not is_location_allowed_for_item_department(line["source"], inventory_item.department_id)
                ):
                    raise serializers.ValidationError({"source": "Kein Zugriff auf diesen Lagerort."})
                stock_filter = {"item": line.get("item"), "item_variant": line.get("item_variant")}
                if line.get("source"):
                    stock_filter["location"] = line["source"]
                if inventory_item.department_id is None and not can_manage_department(
                    request.user, None, "inventory.add_transaction"
                ):
                    # A department hands out central articles only from central storage locations.
                    stock_filter["location__department__isnull"] = True
                stocks = list(
                    Stock.objects.select_for_update()
                    .filter(**stock_filter, quantity__gt=0, location__is_member=False)
                    .select_related("location")
                    .order_by("-quantity", "id")
                )
                available = sum(stock.quantity for stock in stocks)
                if available < line["quantity"]:
                    if not data["order_missing"]:
                        label = str(line.get("item") or line["item_variant"])
                        raise serializers.ValidationError(
                            {
                                "items": [
                                    f"{label}: nur {available} verfügbar, {line['quantity']} angefordert. "
                                    "Der Bestand hat sich möglicherweise inzwischen geändert. Für fehlende "
                                    "Artikel muss die Bestellung bestätigt werden."
                                ]
                            }
                        )
                    if available:
                        source_stocks.append(({**line, "quantity": available}, stocks))
                    missing_lines.append({**line, "quantity": line["quantity"] - available})
                    continue
                source_stocks.append((line, stocks))

            member_location = StorageLocation.objects.filter(member=member, is_member=True).first()
            if member_location is None:
                member_location = StorageLocation.objects.create(
                    name=f"{member.name} {member.lastname}",
                    is_member=True,
                    member=member,
                    department=member.departments.first(),
                )

            order = None
            if missing_lines:
                order_department = member.departments.order_by("pk").first()
                if order_department is None:
                    raise serializers.ValidationError(
                        {
                            "order": "Fehlende Artikel können nicht bestellt werden, weil das Mitglied "
                            "keiner Abteilung zugeordnet ist."
                        }
                    )
                order_lines = []
                default_order_status = OrderStatus.objects.filter(code="NEW").first()
                if not default_order_status:
                    default_order_status = OrderStatus.objects.filter(code="ORDERED").first()
                if not default_order_status:
                    default_order_status = OrderStatus.objects.first()
                if default_order_status is None:
                    raise serializers.ValidationError({"order": "Kein Bestellstatus ist konfiguriert."})

                for line in missing_lines:
                    inventory_item = line.get("item") or line["item_variant"].parent_item
                    orderable_item = (
                        OrderableItem.objects.filter(inventory_item=inventory_item, is_active=True)
                        .order_by("id")
                        .first()
                    )
                    if orderable_item is None:
                        # Orders always reference an inventory item; provision the bridge row on demand.
                        orderable_item = sync_orderable_item(inventory_item)
                    size = ""
                    if line.get("item_variant"):
                        size = next(iter(line["item_variant"].variant_attributes.values()), "")
                    order_lines.append(
                        {
                            "item": orderable_item.pk,
                            "size": size,
                            "quantity": line["quantity"],
                            "status": default_order_status.pk,
                            "notes": "Vorgemerkte Ausleihe aus der Kleiderkammer",
                        }
                    )

                order_serializer = OrderCreateSerializer(
                    data={
                        "member": member.pk,
                        "department": order_department.pk,
                        "notes": data["note"] or "Bestellung für fehlende Ausleihartikel",
                        "items": order_lines,
                    },
                    context={"request": request},
                )
                order_serializer.is_valid(raise_exception=True)
                order = order_serializer.save()

            created_transactions = []
            for line, stocks in source_stocks:
                remaining = line["quantity"]
                for source_stock in stocks:
                    quantity = min(remaining, source_stock.quantity)
                    transaction_serializer = TransactionSerializer(
                        data={
                            "transaction_type": "LOAN",
                            "item": line.get("item").pk if line.get("item") else None,
                            "item_variant": line.get("item_variant").pk if line.get("item_variant") else None,
                            "source": source_stock.location.pk,
                            "target": member_location.pk,
                            "quantity": quantity,
                            "note": data["note"],
                        },
                        context={"request": request},
                    )
                    transaction_serializer.is_valid(raise_exception=True)
                    try:
                        created_transactions.append(transaction_serializer.save())
                    except DjangoValidationError as exc:
                        raise serializers.ValidationError({"items": exc.messages}) from exc
                    remaining -= quantity
                    if remaining == 0:
                        break

        return Response(
            {
                "transactions": TransactionSerializer(created_transactions, many=True).data,
                "order": OrderDetailSerializer(order).data if order else None,
                "missing_count": len(missing_lines),
            },
            status=status.HTTP_201_CREATED,
        )

    def _accessible_member(self, request, member_id):
        """Return ``(member, None)`` or ``(None, error response)`` for a booking target member."""
        try:
            member = Member.objects.get(pk=member_id)
        except Member.DoesNotExist:
            return None, Response({"detail": "Mitglied nicht gefunden."}, status=status.HTTP_404_NOT_FOUND)
        if not is_org_wide_user(request.user):
            allowed_departments = get_user_department_ids(request.user)
            member_departments = set(member.departments.values_list("id", flat=True))
            if not member_departments.intersection(allowed_departments):
                return None, Response({"detail": "Kein Zugriff auf dieses Mitglied."}, status=status.HTTP_403_FORBIDDEN)
        return member, None

    @action(detail=False, methods=["post"], url_path="batch-return")
    def batch_return(self, request):
        return run_idempotent_booking(
            request,
            lambda: self._batch_return_impl(request),
            replay_allowed=lambda data: all(
                self.get_queryset().filter(pk=movement["id"]).exists() for movement in data.get("transactions", [])
            ),
        )

    def _batch_return_impl(self, request):
        """Take back several issued articles or part quantities from one member atomically."""
        input_serializer = BatchReturnSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        data = input_serializer.validated_data

        member, denied = self._accessible_member(request, data["member"])
        if denied is not None:
            return denied
        member_location = StorageLocation.objects.filter(member=member, is_member=True).first()
        if member_location is None:
            raise serializers.ValidationError({"member": "An dieses Mitglied ist nichts ausgegeben."})

        with db_transaction.atomic():
            # Lock the member's rows in one stable order before checking the held quantities.
            identities = Q(pk__in=[])
            for line in data["items"]:
                identities |= Q(item=line.get("item"), item_variant=line.get("item_variant"))
            held = {
                (stock.item_id, stock.item_variant_id): stock.quantity
                for stock in Stock.objects.select_for_update()
                .filter(identities, location=member_location)
                .order_by("pk")
            }
            shortages = []
            for line in data["items"]:
                identity = (getattr(line.get("item"), "pk", None), getattr(line.get("item_variant"), "pk", None))
                quantity = held.get(identity, 0)
                if quantity < line["quantity"]:
                    label = str(line.get("item") or line["item_variant"])
                    shortages.append(f"{label}: {quantity} ausgegeben, {line['quantity']} zur Rücknahme angegeben.")
            if shortages:
                raise serializers.ValidationError({"items": shortages})

            created_transactions = []
            for line in data["items"]:
                target = line.get("target") or return_target(
                    member_location, line.get("item"), line.get("item_variant")
                )
                if target is None:
                    label = str(line.get("item") or line["item_variant"])
                    raise serializers.ValidationError(
                        {"items": [f"{label}: kein Ausgabeort bekannt. Bitte einen Lagerort für die Rücknahme wählen."]}
                    )
                transaction_serializer = TransactionSerializer(
                    data={
                        "transaction_type": "RETURN",
                        "item": line.get("item").pk if line.get("item") else None,
                        "item_variant": line.get("item_variant").pk if line.get("item_variant") else None,
                        "source": member_location.pk,
                        "target": target.pk,
                        "quantity": line["quantity"],
                        "note": data["note"],
                    },
                    context={"request": request},
                )
                transaction_serializer.is_valid(raise_exception=True)
                try:
                    created_transactions.append(transaction_serializer.save())
                except DjangoValidationError as exc:
                    raise serializers.ValidationError({"items": exc.messages}) from exc

        return Response(
            {
                "transactions": TransactionSerializer(created_transactions, many=True).data,
                "returned_quantity": sum(movement.quantity for movement in created_transactions),
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=False, methods=["get"], url_path="discard-statistics")
    def discard_statistics(self, request):
        """Breakdown of discarded items by reason, category, and time period."""
        discard_qs = self.get_queryset().filter(transaction_type="DISCARD")

        by_reason = list(
            discard_qs.values("discard_reason")
            .annotate(count=Count("id"), total_quantity=Sum("quantity"))
            .order_by("-total_quantity")
        )

        by_category_raw = (
            discard_qs.select_related("item__category", "item_variant__parent_item__category")
            .values("item__category__name", "item_variant__parent_item__category__name")
            .annotate(count=Count("id"), total_quantity=Sum("quantity"))
            .order_by("-total_quantity")
        )

        category_stats: dict = {}
        for entry in by_category_raw:
            cat_name = entry["item__category__name"] or entry["item_variant__parent_item__category__name"]
            if cat_name:
                if cat_name not in category_stats:
                    category_stats[cat_name] = {"category": cat_name, "count": 0, "total_quantity": 0}
                category_stats[cat_name]["count"] += entry["count"]
                category_stats[cat_name]["total_quantity"] += entry["total_quantity"] or 0

        now = timezone.now()
        by_time_period = {
            "last_30_days": discard_qs.filter(date__gte=now - timedelta(days=30)).aggregate(
                count=Count("id"), total_quantity=Sum("quantity")
            ),
            "last_6_months": discard_qs.filter(date__gte=now - timedelta(days=180)).aggregate(
                count=Count("id"), total_quantity=Sum("quantity")
            ),
            "all_time": discard_qs.aggregate(count=Count("id"), total_quantity=Sum("quantity")),
        }

        recent_discards = discard_qs.select_related(
            "item", "item_variant", "item_variant__parent_item", "source", "user"
        ).order_by("-date")[:10]

        return Response(
            {
                "by_reason": by_reason,
                "by_category": list(category_stats.values()),
                "by_time_period": by_time_period,
                "recent_discards": TransactionSerializer(recent_discards, many=True).data,
            }
        )

    # Own global privacy right; booking rights are deliberately not required.
    @action(detail=False, methods=["post"], url_path="clear-former-member-names", permission_classes=[IsAuthenticated])
    def clear_former_member_names(self, request):
        """Clear all former member names from transactions (DSGVO compliance).

        Requires the ``inventory.clear_former_member_names`` permission.
        Resets the ``former_member_name`` field on every transaction that has one.
        """
        if not request.user.has_perm("inventory.clear_former_member_names"):
            return Response(
                {"detail": "Keine Berechtigung zum Löschen ehemaliger Mitgliedsnamen."},
                status=status.HTTP_403_FORBIDDEN,
            )
        cleared_count = Transaction.objects.clear_former_member_names()
        return Response({"cleared_count": cleared_count})
