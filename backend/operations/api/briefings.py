"""Einweisungen: Teilnehmende bestätigen selbst, alles andere mit ``operations.*_briefing`` in der Abteilung."""

from datetime import timedelta

from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import SAFE_METHODS, IsAuthenticated
from rest_framework.response import Response

from equipment.api.permissions import filter_visible
from equipment.models import Asset
from members.models import Member
from operations.access import allowed_departments, may
from operations.api.serializers import asset_ref, member_name
from operations.models import Briefing, BriefingMaterial, BriefingParticipant
from portal.people import portal_self


class ParticipantSerializer(serializers.ModelSerializer):
    member_name = serializers.SerializerMethodField()

    class Meta:
        model = BriefingParticipant
        fields = ["id", "member", "member_name", "attended", "answer", "answer_text", "answered_at"]
        read_only_fields = ["answered_at"]

    def get_member_name(self, obj):
        return member_name(obj.member)


class BriefingSerializer(serializers.ModelSerializer):
    participants = ParticipantSerializer(many=True, read_only=True)
    materials = serializers.SerializerMethodField()
    member_ids = serializers.ListField(child=serializers.IntegerField(), write_only=True, required=False)
    asset_ids = serializers.ListField(child=serializers.IntegerField(), write_only=True, required=False)

    class Meta:
        model = Briefing
        fields = [
            "id",
            "department",
            "number",
            "title",
            "kind",
            "topic",
            "starts_at",
            "ends_at",
            "repeat_on",
            "leader",
            "place",
            "report",
            "participants",
            "materials",
            "member_ids",
            "asset_ids",
        ]

    def get_materials(self, obj):
        return [asset_ref(m.asset) for m in obj.materials.select_related("asset")]

    def _links(self, briefing, member_ids, asset_ids):
        if member_ids is not None:
            members = Member.objects.filter(pk__in=member_ids, departments=briefing.department_id)
            briefing.participants.exclude(member__in=members).delete()
            for member in members:
                BriefingParticipant.objects.get_or_create(briefing=briefing, member=member)
        if asset_ids is not None:
            briefing.materials.exclude(asset_id__in=asset_ids).delete()
            usable = Q(department_id=briefing.department_id) | Q(department__isnull=True)
            visible = filter_visible(Asset.objects.all(), self.context["request"].user).values("pk")
            for asset in Asset.objects.filter(usable | Q(pk__in=visible), pk__in=asset_ids):
                BriefingMaterial.objects.get_or_create(briefing=briefing, asset=asset)

    def create(self, validated_data):
        member_ids, asset_ids = validated_data.pop("member_ids", None), validated_data.pop("asset_ids", None)
        briefing = super().create(validated_data)
        self._links(briefing, member_ids, asset_ids)
        return briefing

    def update(self, instance, validated_data):
        member_ids, asset_ids = validated_data.pop("member_ids", None), validated_data.pop("asset_ids", None)
        briefing = super().update(instance, validated_data)
        self._links(briefing, member_ids, asset_ids)
        return briefing


class BriefingViewSet(viewsets.ModelViewSet):
    """``/operations/briefings/``: Einweisungen; ``due/`` = Wiederholung in den nächsten 60 Tagen oder überfällig."""

    permission_classes = [IsAuthenticated]
    serializer_class = BriefingSerializer
    pagination_class = None

    def get_queryset(self):
        return Briefing.objects.filter(
            department_id__in=allowed_departments(self.request.user, "operations.view_briefing")
        ).prefetch_related("participants__member")

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if request.method in SAFE_METHODS or getattr(self, "action", "") == "answer":
            return
        perm = {"POST": "add", "DELETE": "delete"}.get(request.method, "change")
        self._perm = f"operations.{perm}_briefing"

    def _check(self, department_id):
        if not may(self.request.user, self._perm, department_id):
            raise PermissionDenied("Keine Berechtigung für Einweisungen dieser Abteilung.")

    def perform_create(self, serializer):
        self._check(serializer.validated_data["department"].pk)
        serializer.save(created_by=self.request.user)

    def perform_update(self, serializer):
        self._check(serializer.instance.department_id)
        if "department" in serializer.validated_data:
            self._check(serializer.validated_data["department"].pk)
        serializer.save()

    def perform_destroy(self, instance):
        self._check(instance.department_id)
        instance.delete()

    @action(detail=False, methods=["get"])
    def due(self, request):
        limit = timezone.localdate() + timedelta(days=60)
        rows = self.get_queryset().filter(repeat_on__isnull=False, repeat_on__lte=limit).order_by("repeat_on")
        # nur die jeweils letzte Einweisung zu einem Titel zählt
        latest = {}
        for briefing in self.get_queryset().order_by("starts_at"):
            latest[(briefing.department_id, briefing.title.casefold())] = briefing.pk
        return Response(
            [
                {"id": b.pk, "title": b.title, "repeat_on": b.repeat_on, "overdue": b.repeat_on < timezone.localdate()}
                for b in rows
                if latest.get((b.department_id, b.title.casefold())) == b.pk
            ]
        )

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated])
    def answer(self, request, pk=None):
        """Eigene Rückmeldung zur Einweisung: verstanden (``yes``) oder Rückfrage (``no`` + Text)."""
        member = portal_self(request.user)
        participant = BriefingParticipant.objects.filter(briefing_id=pk, member=member).first() if member else None
        if participant is None:
            raise PermissionDenied("Du bist bei dieser Einweisung nicht eingetragen.")
        answer = request.data.get("answer")
        if answer not in ("yes", "no"):
            raise ValidationError({"answer": "yes oder no."})
        participant.answer = answer
        participant.answer_text = str(request.data.get("text") or "")[:255]
        participant.answered_at = timezone.now()
        participant.save()
        return Response(ParticipantSerializer(participant).data)
