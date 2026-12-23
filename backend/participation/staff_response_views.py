"""Answers of the staff for one service, as planners and readers see them (issue #57).

GET participation/sessions/<id>/staff-responses/          numbers and people
PUT participation/sessions/<id>/staff-responses/<user>/   record an answer given by phone or in person
"""

from django.contrib.auth import get_user_model
from rest_framework.response import Response

from . import service
from .audience import wants_staff_answers
from .duty_views import StaffResponseInput
from .service import ParticipationError
from .staff_responses import count_states, responses_for, set_staff_response, staff_deadline
from .staff_views import StaffView, can_manage, can_read_notes, error_response


def person_payload(user, response, *, reasons):
    body = {
        "user_id": user.pk,
        "name": user.get_full_name() or user.username,
        "state": response.state if response else "open",
        "late": bool(response and response.late),
        "source": response.source if response else None,
        "responded_at": response.responded_at if response else None,
        "version": response.version if response else 0,
    }
    # Reasons may concern health: only for those who plan the service (D4).
    body["reason_category"] = response.reason_category if response and reasons else ""
    body["reason_note"] = response.reason_note if response and reasons else None
    return body


def responses_payload(session, user):
    participation, _ = service.participation_for(session)
    defaults = service.effective_defaults(session.department_id)
    responses = responses_for(session, participation, defaults)
    accounts = get_user_model().objects.filter(pk__in=responses).order_by("last_name", "first_name", "username")
    reasons = can_read_notes(user, session)
    return {
        "request": wants_staff_answers(participation, defaults),
        "closes_at": staff_deadline(session, participation, defaults),
        "requested_at": participation.staff_requested_at,
        "restricted": session.restricted,
        "can_manage": can_manage(user, session),
        "counts": count_states(responses),
        "people": [person_payload(account, responses[account.pk], reasons=reasons) for account in accounts],
    }


class StaffResponsesView(StaffView):
    def get(self, request, session_id):
        session = self.session_for(request, session_id, write=False)
        return Response(responses_payload(session, request.user))


class StaffResponseDetailView(StaffView):
    def put(self, request, session_id, user_id):
        session = self.session_for(request, session_id, write=True)
        data = StaffResponseInput(data=request.data)
        data.is_valid(raise_exception=True)
        values = dict(data.validated_data)
        try:
            set_staff_response(session.pk, user_id, values.pop("state"), actor=request.user, **values)
        except ParticipationError as error:
            return error_response(error)
        return Response(responses_payload(session, request.user))
