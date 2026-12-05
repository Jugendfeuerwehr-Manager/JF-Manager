"""
ViewSets for StorageLocation — including member equipment lookups.
"""

from django.db import transaction as db_transaction
from django.db.models import Q, Sum
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import SAFE_METHODS
from rest_framework.response import Response

from departments.mixins import DepartmentScopeViewSetMixin
from inventory.models import Stock, StorageLocation, Transaction
from inventory.services.locations import inherit_parent_sharing, update_location
from jf_manager_backend.mixins import BasePermissionedViewSet

from .access import (
    can_manage_department,
    filter_item_department_queryset_for_user,
    get_user_department_ids,
    is_org_wide_user,
    visible_item_department_ids,
)
from .serializers import StockSerializer, StorageLocationSerializer, TransactionSerializer


class StorageLocationViewSet(DepartmentScopeViewSetMixin, BasePermissionedViewSet, viewsets.ModelViewSet):
    queryset = StorageLocation.objects.select_related("parent", "member", "department")
    serializer_class = StorageLocationSerializer
    include_central_records = True
    search_fields = ["name", "parent__name", "member__name", "member__lastname"]
    filterset_fields = ["parent", "is_member", "member"]

    def check_object_permissions(self, request, obj):
        super().check_object_permissions(request, obj)
        if request.method not in SAFE_METHODS:
            codename = "delete" if request.method == "DELETE" else "change"
            permission = f"inventory.{codename}_storagelocation"
            if not can_manage_department(request.user, obj.department_id, permission):
                raise PermissionDenied("Keine Berechtigung für diesen Lagerort.")

    @action(detail=False, methods=["get"], url_path="share-departments")
    def share_departments(self, request):
        """Departments a location can be shared with.

        The department list itself only shows a user their own departments; whoever
        manages locations needs the names of all active departments to share with.
        """
        from departments.models import Department

        if visible_item_department_ids(request.user, "inventory.change_storagelocation") == set():
            raise PermissionDenied("Keine Berechtigung, Lagerorte freizugeben.")
        departments = Department.objects.filter(is_active=True).order_by("name").values("id", "name", "code", "color")
        return Response({"results": list(departments)})

    def perform_create(self, serializer):
        with db_transaction.atomic():
            super().perform_create(serializer)
            if "shared_with" not in serializer.validated_data:
                inherit_parent_sharing(serializer.instance)

    def perform_update(self, serializer):
        update_location(serializer)

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.request.method != "GET":
            return queryset
        user = self.request.user
        allowed_ids = visible_item_department_ids(user, "inventory.view_storagelocation")
        # Locations another department shared are visible to the departments they were shared with.
        requested = self._resolve_requested_department(user)
        shared_ids = {requested} if requested is not None else allowed_ids
        if shared_ids:
            if allowed_ids is not None:
                shared_ids = shared_ids & allowed_ids
            shared = StorageLocation.objects.filter(shared_with__in=shared_ids, is_member=False)
            queryset = StorageLocation.objects.filter(
                Q(pk__in=queryset.values("pk")) | Q(pk__in=shared.values("pk"))
            ).select_related("parent", "member", "department")
        if allowed_ids is None:
            return queryset.prefetch_related("shared_with")
        return (
            queryset.filter(Q(member__isnull=True) | Q(member__departments__id__in=allowed_ids))
            .distinct()
            .prefetch_related("shared_with")
        )

    def _assert_member_access(self, member):
        """Assert that the current user has access to the given member. Raises PermissionDenied if not.

        Args:
            member: The member instance to check access for.

        Raises:
            PermissionDenied: If the current user does not have access to the member.
        """
        user = self.request.user
        member_department_ids = set(member.departments.values_list("id", flat=True))
        if self.request.method != "GET":
            allowed_department_ids = None if is_org_wide_user(user) else get_user_department_ids(user)
        else:
            allowed_department_ids = visible_item_department_ids(user, "inventory.view_storagelocation")

        if allowed_department_ids is None:
            return
        if not member_department_ids.intersection(allowed_department_ids):
            raise PermissionDenied("Kein Zugriff auf dieses Mitglied.")
        try:
            location_department_id = member.personal_storage_location.department_id
        except StorageLocation.DoesNotExist:
            return
        if location_department_id is not None and location_department_id not in allowed_department_ids:
            raise PermissionDenied("Kein Leserecht für diesen persönlichen Lagerort.")

    @action(detail=True, methods=["get"], url_path="stock")
    def stock(self, request, pk=None):
        location = self.get_object()
        qs = location.stock_set.select_related(
            "item",
            "item_variant",
            "item_variant__parent_item",
            "location",
        )
        qs = filter_item_department_queryset_for_user(qs, request.user, "inventory.view_stock")
        serializer = StockSerializer(qs, many=True)
        total = qs.aggregate(total=Sum("quantity"))["total"] or 0
        return Response({"total": total, "rows": serializer.data})

    def _get_or_create_personal_storage_location(self, request, member):
        """Return the member's personal storage location, auto-creating it if missing."""
        try:
            return member.personal_storage_location, False
        except StorageLocation.DoesNotExist:
            pass
        # If the member has no departments and the user is org-wide, we allow creating the location without a department.
        default_department = member.departments.first()
        if default_department is None and not is_org_wide_user(request.user):
            allowed_department_id = next(iter(get_user_department_ids(request.user)), None)
            if allowed_department_id is not None:
                from departments.models import Department

                default_department = Department.objects.filter(pk=allowed_department_id).first()
        # Create the personal storage location for the member, associating it with the default department if available.
        location = StorageLocation.objects.create(
            name=f"{member.name} {member.lastname}",
            is_member=True,
            member=member,
            parent=None,
            department=default_department,
        )
        return location, True

    @action(detail=False, methods=["get", "post"], url_path="for-member/(?P<member_id>[^/.]+)")
    def for_member(self, request, member_id=None):
        """
        GET returns an existing personal location; POST creates it if needed.
        """
        from members.models import Member

        try:
            member = Member.objects.get(pk=member_id)
        except Member.DoesNotExist:
            return Response({"detail": f"Member with ID {member_id} not found"}, status=status.HTTP_404_NOT_FOUND)

        self._assert_member_access(member)

        if request.method == "GET":
            try:
                location = member.personal_storage_location
            except StorageLocation.DoesNotExist:
                return Response({"detail": "Persönlicher Lagerort nicht vorhanden."}, status=status.HTTP_404_NOT_FOUND)
            created = False
        else:
            try:
                target_department_id = member.personal_storage_location.department_id
            except StorageLocation.DoesNotExist:
                target_department_id = member.departments.values_list("id", flat=True).first()
            if not can_manage_department(request.user, target_department_id, "inventory.add_storagelocation"):
                raise PermissionDenied("Keine Anlegeberechtigung in der Mitgliedsabteilung.")
            location, created = self._get_or_create_personal_storage_location(request, member)
        serializer = self.get_serializer(location)
        return_status = status.HTTP_201_CREATED if created and request.method == "POST" else status.HTTP_200_OK
        return Response(serializer.data, status=return_status)

    @action(detail=False, methods=["get"], url_path="member-equipment/(?P<member_id>[^/.]+)")
    def member_equipment(self, request, member_id=None):
        """Return all equipment currently loaned to a specific member."""
        from members.models import Member

        try:
            member = Member.objects.get(pk=member_id)
        except Member.DoesNotExist:
            return Response({"detail": f"Member with ID {member_id} not found"}, status=status.HTTP_404_NOT_FOUND)

        self._assert_member_access(member)

        try:
            location = member.personal_storage_location
        except StorageLocation.DoesNotExist:
            return Response(
                {
                    "member_id": int(member_id),
                    "member_name": f"{member.name} {member.lastname}",
                    "location_id": None,
                    "equipment": [],
                    "total_items": 0,
                    "recent_transactions": [],
                }
            )

        stock_qs = Stock.objects.filter(location=location, quantity__gt=0).select_related(
            "item", "item_variant", "item_variant__parent_item", "location"
        )
        stock_qs = filter_item_department_queryset_for_user(stock_qs, request.user, "inventory.view_stock")
        total_items = sum(s.quantity for s in stock_qs)

        transactions_qs = Transaction.objects.filter(Q(source=location) | Q(target=location)).select_related(
            "item", "item_variant", "item_variant__parent_item", "source", "target", "user"
        )
        transactions_qs = filter_item_department_queryset_for_user(
            transactions_qs, request.user, "inventory.view_transaction"
        ).order_by("-date")[:20]

        return Response(
            {
                "member_id": int(member_id),
                "member_name": f"{member.name} {member.lastname}",
                "location_id": location.id,
                "equipment": StockSerializer(stock_qs, many=True).data,
                "total_items": total_items,
                "recent_transactions": TransactionSerializer(transactions_qs, many=True).data,
            }
        )
