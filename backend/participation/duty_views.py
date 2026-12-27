"""Own answers of staff accounts, mounted at ``/api/v1/my/duties/`` (issue #57).

GET my/duties/                    upcoming services the account is asked for, and open ones as a linked member
GET my/duties/<id>/               one of them with numbers (and names, if the account may see the exercise)
PUT my/duties/<id>/response/      {state: yes|no, reason_category, reason_note, version}
"""

from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from portal.permissions import StaffAccountRequired

from .duties import duty_detail, duty_or_none, duty_payload, open_member_sessions, upcoming_duties
from .models import StaffResponse
from .service import ParticipationError
from .staff_responses import set_staff_response
from .staff_views import error_response
from .throttles import PortalWriteThrottle

WINDOW_DAYS = 365


class StaffResponseInput(serializers.Serializer):
    state = serializers.ChoiceField(choices=StaffResponse.State.choices)
    reason_category = serializers.CharField(allow_blank=True, required=False, default="", max_length=12)
    reason_note = serializers.CharField(allow_blank=True, required=False, default="", max_length=200)
    version = serializers.IntegerField(min_value=0, required=False, allow_null=True, default=None)


class DutyView(APIView):
    # No model right: every staff account may answer for itself. The binding is "was asked", checked
    # per service; anything else answers 404. Portal accounts are kept out by StaffAccountRequired.
    permission_classes = [StaffAccountRequired, IsAuthenticated]

    def duty_for(self, request, session_id):
        duty = duty_or_none(request.user, session_id)
        if duty is None:
            raise NotFound("Dienst nicht gefunden.")
        return duty


class DutyListView(DutyView):
    def get(self, request):
        now = timezone.now()
        duties = upcoming_duties(request.user, timezone.localdate() + timedelta(days=WINDOW_DAYS), now)
        rows = [duty_payload(duty, now) for duty in duties]
        # Own services as a linked member that need an answer; empty without a confirmed link.
        member_open = open_member_sessions(request.user, duties, now)
        open_as_staff = sum(row["state"] == "open" and row["may_answer"] for row in rows)
        return Response({"duties": rows, "member_open": member_open, "open_count": open_as_staff + len(member_open)})


class DutyDetailView(DutyView):
    def get(self, request, session_id):
        return Response(duty_detail(request.user, self.duty_for(request, session_id)))


class DutyResponseView(DutyView):
    throttle_classes = [PortalWriteThrottle]

    def put(self, request, session_id):
        self.duty_for(request, session_id)
        data = StaffResponseInput(data=request.data)
        data.is_valid(raise_exception=True)
        values = dict(data.validated_data)
        try:
            set_staff_response(session_id, request.user.pk, values.pop("state"), actor=request.user, **values)
        except ParticipationError as error:
            return error_response(error)
        return Response(duty_detail(request.user, self.duty_for(request, session_id)))
