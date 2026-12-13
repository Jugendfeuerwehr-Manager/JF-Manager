"""Ehrungen und Beförderungen: Regeln ansehen/pflegen, fällige Mitglieder, Ehrung/Beförderung eintragen.

Regeln aus MPF sind hier nur lesbar (gepflegt in MPF); eigene Regeln mit ``awards.add/change/delete_awardrule``.
Die Vorschlagsliste zeigt Mitglieder der Abteilungen, in denen die Person den Werdegang sehen darf
(``members.view_event``); Eintragen braucht ``members.add_event`` (Beförderung zusätzlich ``members.change_member``).
"""

from datetime import date

from django.db import transaction
from django.db.models import Prefetch
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import SAFE_METHODS, IsAuthenticated
from rest_framework.response import Response

from awards.engine import DEPARTMENT_KIND, HONOUR_TYPE, RANK_TYPE, proposals
from awards.models import AwardRule
from departments.models import Department
from departments.role_assignments import scoped_permission
from members.models import Event, EventType, Member

VIEW_EVENTS = "members.view_event"
ADD_EVENT = "members.add_event"
CHANGE_MEMBER = "members.change_member"


class ConditionSerializer(serializers.Serializer):
    type = serializers.ChoiceField(choices=["require", "exclude"])
    category = serializers.CharField(max_length=60)
    value = serializers.CharField(max_length=60)


class RuleSerializer(serializers.ModelSerializer):
    conditions = ConditionSerializer(many=True, required=False)
    from_mpf = serializers.BooleanField(read_only=True)
    kind_display = serializers.CharField(source="get_kind_display", read_only=True)

    class Meta:
        model = AwardRule
        fields = [
            "id",
            "kind",
            "kind_display",
            "name",
            "person_kind",
            "level",
            "years_of_service",
            "service_from_age",
            "counts_active",
            "counts_other",
            "gender",
            "previous_rank",
            "years_in_rank",
            "min_age",
            "required_course",
            "course_count",
            "other_course",
            "other_course_count",
            "position",
            "conditions",
            "is_active",
            "from_mpf",
        ]

    def validate_person_kind(self, value):
        if value not in DEPARTMENT_KIND:
            raise ValidationError("PER, JUG oder KIN.")
        return value


def _departments(user, perm):
    return [d for d in Department.objects.filter(is_active=True) if scoped_permission(user, perm, d.pk)]


class RuleViewSet(viewsets.ModelViewSet):
    """``/awards/rules/``"""

    permission_classes = [IsAuthenticated]
    serializer_class = RuleSerializer
    pagination_class = None
    queryset = AwardRule.objects.all()

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        user = request.user
        if request.method in SAFE_METHODS:
            if not (user.is_superuser or _departments(user, VIEW_EVENTS)):
                raise PermissionDenied("Keine Berechtigung für Ehrungen und Beförderungen.")
            return
        perm = {"POST": "awards.add_awardrule", "DELETE": "awards.delete_awardrule"}.get(
            request.method, "awards.change_awardrule"
        )
        if not (user.is_superuser or user.has_perm(perm)):
            raise PermissionDenied("Keine Berechtigung, Regeln zu pflegen.")

    # Regeln (auch aus MPF) sind hier pflegbar; Änderungen gehen über den Connector nach PAR_EHR/PAR_BEFOERD zurück.
    def perform_update(self, serializer):
        if (
            serializer.instance.from_mpf
            and serializer.validated_data.get("kind", serializer.instance.kind) != serializer.instance.kind
        ):
            raise ValidationError({"kind": "Die Art einer Regel aus MPF lässt sich nicht ändern (andere Tabelle)."})
        serializer.save()


class ProposalViewSet(viewsets.ViewSet):
    """``/awards/proposals/?year=2026&department=3``: fällige und bald fällige Ehrungen/Beförderungen."""

    permission_classes = [IsAuthenticated]

    def list(self, request):
        try:
            year = int(request.query_params.get("year") or date.today().year)
        except ValueError as exc:
            raise ValidationError({"year": "Bitte ein Jahr angeben."}) from exc
        departments = _departments(request.user, VIEW_EVENTS)
        if request.query_params.get("department"):
            departments = [d for d in departments if str(d.pk) == request.query_params["department"]]
        if not departments:
            raise PermissionDenied("Keine Berechtigung für Ehrungen und Beförderungen.")
        members = (
            Member.objects.filter(departments__in=departments, left_at__isnull=True)
            .distinct()
            .select_related("group")
            .prefetch_related(
                Prefetch("event_set", queryset=Event.objects.select_related("type")),
                "qualifications__type",
                "departments",
            )
        )
        rules = list(AwardRule.objects.filter(is_active=True))
        rows = []
        incomplete = set()
        for proposal in proposals(members, rules, date(year, 12, 31)):
            status = proposal.status
            if status == "incomplete":
                incomplete.add(proposal.member.pk)
            if status in ("open", "incomplete"):
                continue
            member = proposal.member
            rows.append(
                {
                    "member": {
                        "id": member.pk,
                        "name": f"{member.name} {member.lastname}".strip(),
                        "rank": member.rank,
                    },
                    "rule": {"id": proposal.rule.pk, "kind": proposal.rule.kind, "name": proposal.rule.name},
                    "status": status,
                    "checks": [{"label": c.label, "ok": c.ok} for c in proposal.checks],
                }
            )
        rows.sort(key=lambda r: (r["status"] != "due", r["rule"]["kind"], r["rule"]["name"], r["member"]["name"]))
        # Mitglieder, bei denen Eintritts-/Geburtsdatum oder „Dienstgrad seit“ fehlt: nur gezählt, nicht vorgeschlagen
        return Response({"year": year, "results": rows, "incomplete_members": len(incomplete)})

    @action(detail=False, methods=["post"])
    def grant(self, request):
        """Ehrung bzw. Beförderung als Werdegang-Eintrag eintragen (geht auch nach MPF ``PER_HIST``)."""
        try:
            member = Member.objects.get(pk=int(request.data.get("member")))
            rule = AwardRule.objects.get(pk=int(request.data.get("rule")))
            day = date.fromisoformat(str(request.data.get("date") or date.today().isoformat()))
        except (Member.DoesNotExist, AwardRule.DoesNotExist, TypeError, ValueError) as exc:
            raise ValidationError({"detail": "Mitglied, Regel oder Datum ungültig."}) from exc
        department_ids = set(member.departments.values_list("pk", flat=True))

        def allowed(perm):
            return request.user.is_superuser or any(scoped_permission(request.user, perm, pk) for pk in department_ids)

        if not allowed(ADD_EVENT) or (rule.kind == AwardRule.Kind.PROMOTION and not allowed(CHANGE_MEMBER)):
            raise PermissionDenied("Keine Berechtigung, den Werdegang dieses Mitglieds zu ändern.")
        type_name = HONOUR_TYPE if rule.kind == AwardRule.Kind.HONOUR else RANK_TYPE
        with transaction.atomic():
            event_type = EventType.objects.filter(name=type_name, department__isnull=True).first()
            event_type = event_type or EventType.objects.create(name=type_name)
            if rule.kind == AwardRule.Kind.PROMOTION:
                # bisheriger Dienstgrad endet mit der Beförderung
                previous = Event.objects.filter(member=member, type__name=RANK_TYPE, end_date__isnull=True)
                for old in previous.exclude(title__iexact=rule.name):
                    old.end_date = day
                    old.save()  # einzeln speichern: geht auch nach MPF
                member.rank = rule.name[:60]
                member.save()
            event = Event.objects.create(
                member=member, type=event_type, title=rule.name[:200], datetime=day, created_by=request.user
            )
        return Response({"event": event.pk, "rank": member.rank}, status=201)
