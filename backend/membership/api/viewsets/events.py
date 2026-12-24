from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import mixins, viewsets
from rest_framework.permissions import IsAuthenticated

from departments.mixins import DepartmentScopeViewSetMixin
from membership.api.permissions import MemberRightsPermissions
from membership.api.serializers.events import MembershipEventCorrectionSerializer, MembershipEventSerializer
from membership.models import MembershipEvent
from membership.services import lifecycle


@extend_schema_view(
    list=extend_schema(summary="Membership movements (filter by member, department, kind, year)"),
    partial_update=extend_schema(summary="Correct date, kind, exit reason or note of a movement"),
    destroy=extend_schema(summary="Remove a wrongly logged join or exit"),
)
class MembershipEventViewSet(
    DepartmentScopeViewSetMixin,
    mixins.ListModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    queryset = MembershipEvent.objects.select_related("department", "member", "from_status", "to_status", "created_by")
    permission_classes = [IsAuthenticated, MemberRightsPermissions]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = {"member": ["exact"], "department": ["exact"], "kind": ["exact", "in"], "date": ["year"]}
    http_method_names = ["get", "patch", "delete", "head", "options"]

    def get_serializer_class(self):
        if self.action == "partial_update":
            return MembershipEventCorrectionSerializer
        return MembershipEventSerializer

    def perform_destroy(self, instance):
        lifecycle.remove_event(instance)
