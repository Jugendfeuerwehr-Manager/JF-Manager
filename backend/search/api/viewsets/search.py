from drf_spectacular.utils import extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle

from search.access import SearchAccess
from search.api.permissions import SearchPermission
from search.api.serializers import (
    CodeRequestSerializer,
    PreviewRequestSerializer,
    RecentRequestSerializer,
    SearchRequestSerializer,
)
from search.providers import get_provider
from search.services import search as service

LIMIT_ALL, LIMIT_ONE_KIND = 5, 20


class SearchThrottle(UserRateThrottle):
    """Fast typing stays far below; copying the member list letter by letter does not."""

    scope = "global_search"
    rate = "240/min"


class SearchViewSet(viewsets.ViewSet):
    """Read-only. POST keeps names out of addresses, access logs and the browser history."""

    permission_classes = [SearchPermission]
    throttle_classes = [SearchThrottle]

    def _input(self, request, serializer_class):
        serializer = serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        return data, SearchAccess(request, data["department"])

    @staticmethod
    def _kinds(access):
        return [
            {"kind": provider.kind, "module": provider.module, "label": provider.label}
            for provider in service.searchable_providers(access)
        ]

    @extend_schema(summary="Search all visible records", request=SearchRequestSerializer, responses={200: dict})
    def create(self, request):
        data, access = self._input(request, SearchRequestSerializer)
        limit = LIMIT_ONE_KIND if data["kind"] else LIMIT_ALL
        found = service.search(access, data["query"], module=data["module"], kind=data["kind"], limit=limit)
        return Response({"kinds": self._kinds(access), **found})

    @extend_schema(summary="Preview of one record", request=PreviewRequestSerializer, responses={200: dict})
    @action(detail=False, methods=["post"])
    def preview(self, request):
        data, access = self._input(request, PreviewRequestSerializer)
        provider = get_provider(data["kind"])
        found = provider and service.preview(access, provider, data["id"])
        if not found:
            # The same answer for unknown, missing and hidden records.
            raise NotFound("Der Eintrag wurde nicht gefunden.")
        return Response(found)

    @extend_schema(summary="Records with a scanned code", request=CodeRequestSerializer, responses={200: dict})
    @action(detail=False, methods=["post"])
    def code(self, request):
        data, access = self._input(request, CodeRequestSerializer)
        return Response({"results": service.by_code(access, data["code"])})

    @extend_schema(summary="Recently opened records", request=RecentRequestSerializer, responses={200: dict})
    @action(detail=False, methods=["post"])
    def recent(self, request):
        data, access = self._input(request, RecentRequestSerializer)
        return Response({"kinds": self._kinds(access), "results": service.recent(access, data["items"])})
