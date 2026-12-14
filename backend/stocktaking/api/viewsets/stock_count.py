from contextlib import contextmanager

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from inventory.api.access import can_manage_department
from inventory.models import Item, StorageLocation
from inventory.services.availability import lookup_code
from jf_manager_backend.mixins import BaseFilterMixin
from stocktaking.api import permissions as rights
from stocktaking.api.serializers import (
    AssignSerializer,
    RecordSerializer,
    ResolveSerializer,
    ReviewStatusSerializer,
    StockCountCreateSerializer,
    StockCountSerializer,
    position_data,
    variant_label,
)
from stocktaking.models import StockCount, StockCountArea, StockCountLine
from stocktaking.services import booking, counting, progress
from stocktaking.services.positions import Reveal, add_suggestions, build_positions

LOCATION_CODE_PREFIX = "jf-lagerort:"


@contextmanager
def domain_errors():
    try:
        yield
    except DjangoValidationError as exc:
        raise ValidationError({"detail": " ".join(exc.messages), "problems": exc.messages}) from exc


class StockCountViewSet(
    BaseFilterMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """Stocktaking (Inventur): count by place or by article, review and book.

    Model permissions do not fit here: counting is its own right and every
    action is checked against the count's own department (``rights``), so the
    class-level check is authentication only.
    """

    permission_classes = [IsAuthenticated]
    serializer_class = StockCountSerializer
    queryset = StockCount.objects.select_related("department", "created_by", "closed_by")
    filterset_fields = ["status", "department"]

    def get_queryset(self):
        return rights.visible_counts(self.request.user).select_related("department", "created_by", "closed_by")

    # ------------------------------------------------------------ helpers
    def _count(self, *, need):
        count = self.get_object()
        allowed = {
            "view": rights.may_view,
            "count": rights.may_count,
            "book": rights.may_book,
        }[need](self.request.user, count)
        if not allowed:
            raise PermissionDenied("Keine Berechtigung für diese Inventur.")
        return count

    def _paginated(self, rows):
        page = self.paginate_queryset(rows)
        return self.get_paginated_response(page)

    # ------------------------------------------------------------ CRUD
    def retrieve(self, request, *args, **kwargs):
        count = self._count(need="view")
        can_book = rights.may_book(request.user, count)
        body = StockCountSerializer(count).data
        body.update(progress.overview(count, can_book=can_book))
        body["can_count"] = rights.may_count(request.user, count)
        body["can_book"] = can_book
        body["can_delete"] = rights.may_delete(request.user, count) and count.status != StockCount.Status.BOOKED
        body["single_location"] = len(body["areas"]) == 1
        return Response(body)

    @extend_schema(request=StockCountCreateSerializer, responses=StockCountSerializer)
    def create(self, request, *args, **kwargs):
        data = StockCountCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        if not rights.may(request.user, values["department"], rights.BOOK):
            raise PermissionDenied("Keine Berechtigung, für diese Abteilung eine Inventur anzulegen.")
        with domain_errors():
            count = counting.start_count(
                department_id=values["department"],
                title=values["title"],
                blind=values["blind"],
                note=values["note"],
                location_ids=values["location_ids"],
                by=request.user,
            )
        return Response(StockCountSerializer(count).data, status=status.HTTP_201_CREATED)

    def destroy(self, request, *args, **kwargs):
        count = self.get_object()
        if not rights.may_delete(request.user, count):
            raise PermissionDenied("Nur Administratoren können eine Inventur löschen.")
        with domain_errors():
            booking.delete(count)
        return Response(status=status.HTTP_204_NO_CONTENT)

    # ------------------------------------------------------------ reading
    @action(detail=True, methods=["get"])
    def positions(self, request, pk=None):
        """Positions of one location (``location``), one article (``item``) or all of them.

        ``reveal=1`` shows expected quantities of a blind count to people who may book.
        ``state`` filters revealed rows: ``deviation``, ``open`` (deviation without reason), ``resolved``.
        """
        count = self._count(need="count")
        location_id = _int(request.query_params.get("location"))
        item_id = _int(request.query_params.get("item"))
        reveal_all = request.query_params.get("reveal") == "1"
        if reveal_all and not rights.may_book(request.user, count):
            raise PermissionDenied("Soll-Mengen sieht während der Inventur nur, wer sie prüft.")
        positions = build_positions(count, location_id=location_id, item_id=item_id)
        reveal = Reveal(count, always=reveal_all)
        if reveal_all or not count.blind:
            add_suggestions(count, positions)
        rows = [position_data(p, revealed=reveal(p)) for p in positions]
        state = request.query_params.get("state")
        if state == "deviation":
            rows = [row for row in rows if row["difference"]]
        elif state == "open":
            rows = [row for row in rows if row["difference"] and not row["resolution"]]
        elif state == "resolved":
            rows = [row for row in rows if row["difference"] and row["resolution"]]
        return self._paginated(rows)

    @action(detail=True, methods=["get"])
    def articles(self, request, pk=None):
        count = self._count(need="count")
        return self._paginated(progress.articles(count, search=request.query_params.get("search", "").strip()))

    @action(detail=True, methods=["get"])
    def catalog(self, request, pk=None):
        """Articles and sizes of the department, to count something that is not expected here."""
        count = self._count(need="count")
        items = Item.objects.filter(department_id=count.department_id).select_related("category")
        search = request.query_params.get("search", "").strip()
        if search:
            items = items.filter(
                Q(name__icontains=search)
                | Q(category__name__icontains=search)
                | Q(identifier1__iexact=search)
                | Q(identifier2__iexact=search)
            )
        ids = [_int(value) for value in request.query_params.get("items", "").split(",") if value]
        if ids:
            items = items.filter(pk__in=[pk for pk in ids if pk])
        items = items.prefetch_related("variants").order_by("category__name", "name")
        page = self.paginate_queryset(list(items))
        rows = [
            {
                "item": item.pk,
                "name": item.name or str(item),
                "category_name": item.category.name if item.category_id else "",
                "is_variant_parent": item.is_variant_parent,
                "variants": [
                    {"id": variant.pk, "label": variant_label(variant)}
                    for variant in sorted(item.variants.all(), key=lambda v: v.pk)
                ]
                if item.is_variant_parent
                else [],
            }
            for item in page
        ]
        return self.get_paginated_response(rows)

    @action(detail=True, methods=["get"])
    def lookup(self, request, pk=None):
        """Resolve a scanned code: a location label or an article/size code."""
        count = self._count(need="count")
        code = request.query_params.get("code", "").strip()
        if not code:
            raise ValidationError({"code": "Kein Code übergeben."})
        if code.lower().startswith(LOCATION_CODE_PREFIX):
            location_id = _int(code[len(LOCATION_CODE_PREFIX) :])
            area = count.areas.filter(location_id=location_id).select_related("location").first()
            if area is None:
                return Response({"code": code, "location": None, "results": []})
            return Response(
                {
                    "code": code,
                    "location": {"area": area.pk, "location": area.location_id, "name": area.location.name},
                    "results": [],
                }
            )
        items = Item.objects.filter(department_id=count.department_id)
        return Response({"code": code, "location": None, "results": lookup_code(items, code)})

    # ------------------------------------------------------------ counting
    @action(detail=True, methods=["post"])
    def record(self, request, pk=None):
        count = self._count(need="count")
        data = RecordSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        with domain_errors():
            line = counting.record(
                count,
                location_id=values["location"],
                item_id=values["item"],
                item_variant_id=values["item_variant"],
                delta=values["delta"],
                quantity=values["quantity"],
                key=values["key"],
                by=request.user,
            )
        return Response(_line_data(line))

    def _area(self, count, area_id):
        return get_object_or_404(StockCountArea.objects.select_related("count"), pk=area_id, count=count)

    def _article(self, count, item_id):
        item = get_object_or_404(Item, pk=item_id, department_id=count.department_id)
        return item, counting.article_progress(count, item)

    @action(detail=True, methods=["post"], url_path=r"areas/(?P<area_id>\d+)/complete")
    def complete_area(self, request, pk=None, area_id=None):
        count = self._count(need="count")
        with domain_errors():
            counting.complete_area(self._area(count, area_id), by=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"], url_path=r"areas/(?P<area_id>\d+)/reopen")
    def reopen_area(self, request, pk=None, area_id=None):
        count = self._count(need="count")
        with domain_errors():
            counting.reopen(self._area(count, area_id), by=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"], url_path=r"areas/(?P<area_id>\d+)/assign")
    def assign_area(self, request, pk=None, area_id=None):
        count = self._count(need="count")
        data = AssignSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        with domain_errors():
            counting.assign(self._area(count, area_id), user=request.user if data.validated_data["take_over"] else None)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"], url_path=r"articles/(?P<item_id>\d+)/complete")
    def complete_article(self, request, pk=None, item_id=None):
        count = self._count(need="count")
        item, _article = self._article(count, item_id)
        with domain_errors():
            counting.complete_article(count, item, by=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"], url_path=r"articles/(?P<item_id>\d+)/reopen")
    def reopen_article(self, request, pk=None, item_id=None):
        count = self._count(need="count")
        _item, article = self._article(count, item_id)
        with domain_errors():
            counting.reopen(article, by=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"], url_path=r"articles/(?P<item_id>\d+)/assign")
    def assign_article(self, request, pk=None, item_id=None):
        count = self._count(need="count")
        data = AssignSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        _item, article = self._article(count, item_id)
        with domain_errors():
            counting.assign(article, user=request.user if data.validated_data["take_over"] else None)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"], url_path=r"lines/(?P<line_id>\d+)/review-status")
    def review_status(self, request, pk=None, line_id=None):
        count = self._count(need="count")
        data = ReviewStatusSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        line = get_object_or_404(StockCountLine, pk=line_id, count=count)
        with domain_errors():
            counting.set_review_status(line, data.validated_data["review_status"])
        return Response(_line_data(line))

    # ------------------------------------------------------------ review and booking
    @action(detail=True, methods=["post"], url_path=r"lines/(?P<line_id>\d+)/resolve")
    def resolve(self, request, pk=None, line_id=None):
        count = self._count(need="book")
        data = ResolveSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        if values["resolution"] == StockCountLine.Resolution.LOAN and not can_manage_department(
            request.user, count.department_id, "inventory.can_rent"
        ):
            raise PermissionDenied("Keine Berechtigung, Material an Mitglieder auszugeben.")
        line = get_object_or_404(StockCountLine, pk=line_id, count=count)
        with domain_errors():
            booking.resolve(
                line,
                by=request.user,
                resolution=values["resolution"],
                discard_reason=values.get("discard_reason", ""),
                member_id=values["member"],
                location_id=values["location"],
                note=values["note"],
            )
        return Response(_line_data(line))

    @action(detail=True, methods=["post"])
    def book(self, request, pk=None):
        count = self._count(need="book")
        if not can_manage_department(request.user, count.department_id, "inventory.add_transaction"):
            raise PermissionDenied("Keine Berechtigung, Bestandsbewegungen zu buchen.")
        with domain_errors():
            count = booking.book(count, by=request.user)
        return Response(StockCountSerializer(count).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        count = self._count(need="book")
        with domain_errors():
            count = booking.cancel(count, by=request.user)
        return Response(StockCountSerializer(count).data)

    @action(detail=True, methods=["get"], url_path="location-labels")
    def location_labels(self, request, pk=None):
        """Codes for printable shelf labels: scanning one opens the area."""
        count = self._count(need="count")
        locations = StorageLocation.objects.filter(pk__in=count.areas.values("location_id")).order_by("name")
        rows = [
            {
                "location": location.pk,
                "name": location.name,
                "path": location.get_full_path(),
                "code": f"{LOCATION_CODE_PREFIX}{location.pk}",
            }
            for location in locations
        ]
        return self._paginated(rows)


def _int(value):
    try:
        return int(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _line_data(line: StockCountLine) -> dict:
    return {
        "id": line.pk,
        "location": line.location_id,
        "item": line.item_id,
        "item_variant": line.item_variant_id,
        "counted": line.counted_quantity,
        "counted_at": line.counted_at,
        "review_status": line.review_status,
        "resolution": line.resolution,
    }
