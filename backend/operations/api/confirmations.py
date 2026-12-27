"""Einsatzbestätigungen an einem Einsatz: Auswahl, Word-Datei, Versand per E-Mail.

Verlangt ``operations.change_operation`` in der Abteilung des Einsatzes, auch nach dem Abschluss: Der Einsatz ändert sich
dadurch nicht. Die Antwort nennt nie eine E-Mail-Adresse, nur ob es eine gibt.
"""

from django.http import HttpResponse
from django.utils import timezone
from django.utils.http import content_disposition_header
from rest_framework import serializers
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from documents.services import pdf
from documents.services.formats import DOCX
from jf_manager_backend.renderers import PassthroughRenderer
from members.models import ExportAudit
from operations import access, confirmations
from operations.confirmations import MAX_EXTRA_MINUTES, MAX_PEOPLE, Participation, Status


class _PersonInput(serializers.Serializer):
    member = serializers.IntegerField(min_value=1)
    started_at = serializers.DateTimeField(required=False)
    ended_at = serializers.DateTimeField(required=False)


class ConfirmationInput(serializers.Serializer):
    people = _PersonInput(many=True, allow_empty=False, max_length=MAX_PEOPLE)
    extra_minutes = serializers.IntegerField(required=False, min_value=0, max_value=MAX_EXTRA_MINUTES)
    template = serializers.IntegerField(required=False, allow_null=True, default=None)


class ConfirmationActionsMixin:
    def _confirmation_operation(self):
        operation = self.get_object()
        access.require(self.request.user, access.CHANGE, operation.department_id)
        return operation

    def _confirmation_input(self, operation):
        """Geprüfte Auswahl: nur Personen dieses Einsatzes, Zeiten im Einsatz, Vorlage der eigenen Abteilung."""
        data = ConfirmationInput(data=self.request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        known = {entry.member.pk: entry for entry in confirmations.participations(operation)}
        people = {}
        for row in values["people"]:
            entry = known.get(row["member"])
            if entry is None:
                raise ValidationError({"people": "Diese Person steht nicht in diesem Einsatz."})
            people[entry.member.pk] = self._checked_times(operation, entry, row)
        template = None
        if values["template"] is not None:
            template = next((t for t in confirmations.templates_for(operation) if t.pk == values["template"]), None)
            if template is None:
                raise ValidationError({"template": "Diese Vorlage gibt es nicht."})
        extra = values.get("extra_minutes")
        return list(people.values()), confirmations.extra_minutes() if extra is None else extra, template

    def _checked_times(self, operation, entry, row):
        start, end = row.get("started_at") or entry.started_at, row.get("ended_at") or entry.ended_at
        name = f"{entry.member.name} {entry.member.lastname}".strip()
        if end is None:
            raise ValidationError({"people": f"{name}: Das Ende fehlt noch."})
        # The form knows no seconds, the alarm does
        if start < operation.alarm_at.replace(second=0, microsecond=0):
            raise ValidationError({"people": f"{name}: Der Beginn liegt vor dem Alarm."})
        if end <= start:
            raise ValidationError({"people": f"{name}: Das Ende liegt vor dem Beginn."})
        if end > timezone.now():
            raise ValidationError({"people": f"{name}: Das Ende liegt in der Zukunft."})
        return Participation(entry.member, start, end)

    def _confirmation_payload(self, operation):
        latest = confirmations.latest(operation)
        return {
            "extra_minutes": confirmations.extra_minutes(),
            "pdf_available": pdf.is_available(),
            "templates": [{"id": t.pk, "name": t.name} for t in confirmations.templates_for(operation)],
            "people": [
                {
                    "member": entry.member.pk,
                    "name": f"{entry.member.name} {entry.member.lastname}".strip(),
                    "started_at": entry.started_at,
                    "ended_at": entry.ended_at,
                    "has_email": bool(confirmations.address_of(entry.member)),
                    "last": self._sending_state(latest.get(entry.member.pk)),
                }
                for entry in confirmations.participations(operation)
            ],
        }

    def _sending_state(self, entry):
        if entry is None:
            return None
        status, error = entry.status, entry.error
        if status in (Status.PENDING, Status.SENDING) and not confirmations.is_running(entry):
            status, error = Status.FAILED, confirmations.INTERRUPTED
        return {"status": status, "error": error, "created_at": entry.created_at, "sent_at": entry.sent_at}

    @action(detail=True, methods=["get", "post"], url_path="confirmations")
    def confirmations(self, request, pk=None):
        """GET: wer eine Bestätigung bekommen kann. POST: an die Ausgewählten als PDF senden (im Hintergrund)."""
        operation = self._confirmation_operation()
        if request.method == "GET":
            return Response(self._confirmation_payload(operation))
        people, extra, template = self._confirmation_input(operation)
        confirmations.request_sending(operation, people, extra, template, request.user)
        return Response(self._confirmation_payload(operation), status=202)

    @action(detail=True, methods=["post"], url_path="confirmations/download", renderer_classes=[PassthroughRenderer])
    def confirmation_file(self, request, pk=None):
        """Word-Datei mit einer Seite je Person, zum Unterschreiben und Stempeln."""
        operation = self._confirmation_operation()
        people, extra, template = self._confirmation_input(operation)
        response = HttpResponse(
            confirmations.word_file(operation, people, extra, template), content_type=DOCX.content_type
        )
        filename = f"Einsatzbestaetigung_{timezone.localtime(operation.alarm_at):%Y-%m-%d}.docx"
        response["Content-Disposition"] = content_disposition_header(True, filename)
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        ExportAudit.objects.create(
            actor_id=request.user.pk,
            action="confirmation_file",
            object_type="operations.operation",
            object_id=operation.pk,
            department_ids=[operation.department_id],
            status_code=200,
        )
        return response
