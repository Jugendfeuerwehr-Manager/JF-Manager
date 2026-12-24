"""GET /api/v1/portal/feedback/?member=<id> — entries shown to parents (issue #58).

Only for the own member record or a child the account still sees (portal/people.py);
foreign ids answer 404 like missing ones. Parents read the text here without a
further confirmation: the portal sign-in is the boundary, mails only point here.
"""

from datetime import timedelta

from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers
from rest_framework.exceptions import NotFound
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.views import APIView

from jf_manager_backend.html_safety import sanitize_note_html
from members.services.parent_notes import portal_entries

from .people import portal_children, portal_self
from .permissions import PortalAccountRequired


class PortalParentNoteSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    date = serializers.DateField()
    type = serializers.CharField(allow_null=True)
    service = serializers.DictField(allow_null=True)
    text = serializers.CharField()
    author = serializers.CharField()
    edited = serializers.BooleanField()


def _entry(event):
    service = event.service
    if service is not None and service.restricted:
        service = None  # hidden services never reach the portal (issue #57)
    author = event.created_by.first_name if event.created_by else ""
    published = event.published_at or event.created_at
    return {
        "id": event.pk,
        "date": event.datetime,
        "type": event.type.name if event.type else None,
        "service": {"date": timezone.localtime(service.start).date(), "topic": service.topic or ""}
        if service is not None
        else None,
        "text": sanitize_note_html(event.text),
        "author": author,
        # Changes after the first publication are marked; parents are not notified again.
        "edited": bool(event.updated_at and published and event.updated_at - published > timedelta(minutes=1)),
    }


class PortalParentNotesView(APIView):
    portal_access = True
    permission_classes = [PortalAccountRequired]

    @extend_schema(
        summary="Feedback for parents of one person",
        parameters=[OpenApiParameter("member", int, required=True)],
        responses={200: PortalParentNoteSerializer(many=True)},
    )
    def get(self, request):
        try:
            member_id = int(request.query_params.get("member", ""))
        except ValueError as exc:
            raise NotFound() from exc
        own = portal_self(request.user)
        member = (
            own
            if own is not None and own.pk == member_id
            else portal_children(request.user).filter(pk=member_id).first()
        )
        if member is None:
            raise NotFound()  # foreign ids look like missing ones (concept 5.2.3)
        paginator = LimitOffsetPagination()
        page = paginator.paginate_queryset(portal_entries(member), request, view=self)
        response = paginator.get_paginated_response([_entry(event) for event in page])
        response["Cache-Control"] = "private, no-store"
        return response
