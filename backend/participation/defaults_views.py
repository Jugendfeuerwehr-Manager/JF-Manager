"""Defaults and staff circles per department (issue #57).

GET  participation/defaults/                   organisation row and the departments the user plans
PUT  participation/defaults/<org|id>/          {values: {...} | null, version}
GET  participation/circles/?department=<id>    circles, default audience, people and roles to choose from
POST participation/circles/                    {department, name, users, roles, is_default}
PUT  participation/circles/<id>/               the same plus {archived, version}

Rights are checked per department (``training.can_manage_training``); the organisation row needs that
right organisation-wide.
"""

from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.response import Response

from departments.models import Department
from training.api.permissions import can_manage_training_department
from training.api.viewsets.template import manageable_department_ids

from .audience import STAFF_RIGHT, circle_user_ids, default_user_ids, department_staff
from .defaults import StaleRow, assignable_roles, clean_reminders, row_values, save_circle, set_defaults
from .models import Mode, ParticipationDefaults, StaffCircle, WaitlistMode
from .service import HARD_DEFAULTS
from .staff_views import StaffView, no_markup
from .template_views import can_manage_org_templates

User = get_user_model()
MAX_OFFSET = 24 * 90


class RemindersField(serializers.JSONField):
    def to_internal_value(self, data):
        try:
            return clean_reminders(super().to_internal_value(data))
        except ValueError as error:
            raise serializers.ValidationError(str(error)) from error


class DefaultsValues(serializers.Serializer):
    mode = serializers.ChoiceField(choices=Mode.choices, required=False)
    registration_offset_h = serializers.IntegerField(min_value=0, max_value=MAX_OFFSET, required=False)
    cancellation_offset_h = serializers.IntegerField(min_value=0, max_value=MAX_OFFSET, required=False)
    waitlist_mode = serializers.ChoiceField(choices=WaitlistMode.choices, required=False)
    urgent_notice_h = serializers.IntegerField(min_value=0, max_value=MAX_OFFSET, required=False)
    staff_request = serializers.BooleanField(required=False)
    staff_response_offset_h = serializers.IntegerField(min_value=0, max_value=MAX_OFFSET, required=False)
    decline_reason_required = serializers.BooleanField(required=False)
    reminders_open = RemindersField(required=False)
    reminders_start = RemindersField(required=False)
    quiet_from = serializers.TimeField(required=False)
    quiet_until = serializers.TimeField(required=False)


class DefaultsInput(serializers.Serializer):
    values = DefaultsValues(allow_null=True)
    version = serializers.IntegerField(min_value=0)


def values_payload(values):
    return {**values, "quiet_from": f"{values['quiet_from']:%H:%M}", "quiet_until": f"{values['quiet_until']:%H:%M}"}


def stale_response():
    return Response(
        {"code": "stale", "detail": "Die Einstellung wurde inzwischen geändert. Bitte neu laden."},
        status=status.HTTP_409_CONFLICT,
    )


class DefaultsView(StaffView):
    def get(self, request):
        departments = manageable_department_ids(request.user)
        if not departments and not can_manage_org_templates(request.user):
            raise PermissionDenied("Keine Berechtigung zur Dienstplanung.")
        rows = {row.department_id: row for row in ParticipationDefaults.objects.all()}
        org = rows.get(None)
        inherited = row_values(org) if org else HARD_DEFAULTS
        return Response(
            {
                "organization": {
                    "own": org is not None,
                    "effective": values_payload(inherited),
                    "editable": can_manage_org_templates(request.user),
                    "version": org.version if org else 0,
                },
                "departments": [
                    {
                        "id": department.pk,
                        "name": department.name,
                        "own": department.pk in rows,
                        "effective": values_payload(
                            row_values(rows[department.pk]) if department.pk in rows else inherited
                        ),
                        "editable": True,
                        "version": rows[department.pk].version if department.pk in rows else 0,
                    }
                    for department in Department.objects.filter(pk__in=departments, is_active=True).order_by("name")
                ],
            }
        )


class DefaultsDetailView(StaffView):
    def put(self, request, scope):
        department = None if scope == "org" else get_object_or_404(Department, pk=scope)
        if department is None and not can_manage_org_templates(request.user):
            raise PermissionDenied("Nur die Organisationsverwaltung kann den Standard ändern.")
        if department is not None and not can_manage_training_department(request.user, department.pk):
            raise PermissionDenied("Keine Berechtigung für diese Abteilung.")
        data = DefaultsInput(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            set_defaults(department=department, **data.validated_data)
        except StaleRow:
            return stale_response()
        return DefaultsView().get(request)


# ----------------------------------------------------------------------------- circles
def person_name(user):
    return user.get_full_name() or user.username


def people_payload(user_ids):
    people = User.objects.filter(pk__in=user_ids).order_by("last_name", "first_name", "username")
    return [{"id": user.pk, "name": person_name(user)} for user in people]


def circle_payload(circle):
    return {
        "id": circle.pk,
        "department": circle.department_id,
        "name": circle.name,
        "users": sorted(user.pk for user in circle.users.all()),
        "roles": sorted(role.pk for role in circle.roles.all()),
        "is_default": circle.is_default,
        "archived": circle.archived_at is not None,
        "version": circle.version,
        # Resolved people: chosen accounts and holders of the roles who still belong to the department.
        "member_ids": sorted(circle_user_ids(circle)),
    }


class CircleInput(serializers.Serializer):
    name = serializers.CharField(max_length=80, trim_whitespace=True, validators=[no_markup])
    users = serializers.ListField(child=serializers.IntegerField(min_value=1), max_length=500, default=list)
    roles = serializers.ListField(child=serializers.IntegerField(min_value=1), max_length=50, default=list)
    is_default = serializers.BooleanField(default=False)
    archived = serializers.BooleanField(default=False)


class NewCircleInput(CircleInput):
    department = serializers.IntegerField(min_value=1)


class ChangedCircleInput(CircleInput):
    version = serializers.IntegerField(min_value=1)


def save_from(circle, data):
    values = dict(data)
    values.pop("department", None)
    return save_circle(circle, user_ids=values.pop("users"), role_ids=values.pop("roles"), **values)


class CirclesView(StaffView):
    def get(self, request):
        raw = request.query_params.get("department", "")
        if not raw.isdigit():
            return Response({"department": "Abteilung angeben."}, status=status.HTTP_400_BAD_REQUEST)
        department_id = int(raw)
        if not can_manage_training_department(request.user, department_id):
            raise PermissionDenied("Keine Berechtigung für diese Abteilung.")
        circles = StaffCircle.objects.filter(department_id=department_id).prefetch_related("users", "roles")
        return Response(
            {
                "circles": [circle_payload(circle) for circle in circles],
                # Who is asked while a service names nobody.
                "default_member_ids": sorted(default_user_ids(department_id)),
                "default_right": STAFF_RIGHT,
                "people": people_payload(department_staff(department_id).values("pk")),
                "roles": [{"id": role.pk, "name": role.name} for role in assignable_roles(department_id)],
            }
        )

    def post(self, request):
        data = NewCircleInput(data=request.data)
        data.is_valid(raise_exception=True)
        department_id = data.validated_data["department"]
        if not can_manage_training_department(request.user, department_id):
            raise PermissionDenied("Keine Berechtigung für diese Abteilung.")
        get_object_or_404(Department, pk=department_id)
        circle = save_from(StaffCircle(department_id=department_id), data.validated_data)
        return Response(circle_payload(circle), status=status.HTTP_201_CREATED)


class CircleDetailView(StaffView):
    def put(self, request, pk):
        circle = StaffCircle.objects.filter(pk=pk).first()
        if circle is None or not can_manage_training_department(request.user, circle.department_id):
            raise NotFound("Personenkreis nicht gefunden.")
        data = ChangedCircleInput(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            circle = save_from(circle, data.validated_data)
        except StaleRow:
            return stale_response()
        return Response(circle_payload(circle))
