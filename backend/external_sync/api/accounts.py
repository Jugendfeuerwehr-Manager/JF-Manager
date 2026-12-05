"""Benutzer & Rechte aus MP-FEUER: Vorschläge ansehen, Konto anlegen/verknüpfen, Rechte freigeben (Phase G)."""

from django.contrib.auth import get_user_model
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import mixins, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from external_sync.models import ExternalAccount
from external_sync.mp_feuer.accounts import approve, diff, enforce
from external_sync.mp_feuer.apply import ApplyError
from members.models import Member

User = get_user_model()
PERMISSION = "departments.can_assign_roles"


class ExternalAccountSerializer(serializers.ModelSerializer):
    user = serializers.SerializerMethodField()
    member = serializers.SerializerMethodField()
    proposal = serializers.SerializerMethodField()
    suggestions = serializers.SerializerMethodField()
    approved_by = serializers.StringRelatedField()

    class Meta:
        model = ExternalAccount
        fields = [
            "id",
            "external_id",
            "username",
            "number",
            "short_sign",
            "first_name",
            "last_name",
            "email",
            "is_admin",
            "is_active_source",
            "uses_directory",
            "profiles",
            "user",
            "member",
            "user_created",
            "approved_at",
            "approved_by",
            "proposal",
            "suggestions",
            "last_seen_at",
        ]

    def get_user(self, obj):
        if obj.user is None:
            return None
        return {
            "id": obj.user.pk,
            "username": obj.user.username,
            "name": obj.user.get_full_name() or obj.user.username,
            "email": obj.user.email,
            "is_active": obj.user.is_active,
        }

    def get_member(self, obj):
        return {"id": obj.member.pk, "name": obj.member.get_full_name()} if obj.member else None

    def get_proposal(self, obj):
        return diff(obj)

    def get_suggestions(self, obj):
        """Mögliche Treffer für die Verknüpfung (vorhandenes Konto, Person) - bestätigt wird von Hand."""
        if obj.user_id and obj.member_id:
            return {"users": [], "members": []}
        users = []
        if not obj.user_id:
            query = Q()
            if obj.username:
                query |= Q(username__iexact=obj.username)
            if obj.email:
                query |= Q(email__iexact=obj.email)
            if obj.first_name and obj.last_name:
                query |= Q(first_name__iexact=obj.first_name, last_name__iexact=obj.last_name)
            if query:
                linked = ExternalAccount.objects.exclude(user=None).values_list("user_id", flat=True)
                users = [
                    {"id": u.pk, "username": u.username, "name": u.get_full_name() or u.username}
                    for u in User.objects.filter(query).exclude(pk__in=linked)[:5]
                ]
        members = []
        if not obj.member_id and obj.first_name and obj.last_name:
            members = [
                {"id": m.pk, "name": m.get_full_name()}
                for m in Member.objects.filter(name__iexact=obj.first_name, lastname__iexact=obj.last_name)[:5]
            ]
        return {"users": users, "members": members}


class ApproveSerializer(serializers.Serializer):
    include_sensitive = serializers.ListField(child=serializers.CharField(), required=False, default=list)
    link_user = serializers.IntegerField(required=False, allow_null=True)
    create_user = serializers.BooleanField(required=False, default=False)
    username = serializers.CharField(required=False, allow_blank=True)
    email = serializers.EmailField(required=False, allow_blank=True)
    member = serializers.IntegerField(required=False, allow_null=True)


class ExternalAccountViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Nur für Personen, die Rollen vergeben dürfen (``departments.can_assign_roles``)."""

    permission_classes = [IsAuthenticated]
    serializer_class = ExternalAccountSerializer
    pagination_class = None

    def get_queryset(self):
        if not self.request.user.has_perm(PERMISSION):
            raise PermissionDenied("Keine Berechtigung, Rollen zu vergeben.")
        return ExternalAccount.objects.select_related("user", "member", "approved_by", "job")

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        account = self.get_object()
        data = ApproveSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        user = get_object_or_404(User, pk=values["link_user"]) if values.get("link_user") else None
        create = (
            {"username": values.get("username"), "email": values.get("email")} if values.get("create_user") else None
        )
        member = get_object_or_404(Member, pk=values["member"]) if values.get("member") else None
        try:
            approve(
                account,
                request.user,
                include_sensitive=values.get("include_sensitive") or [],
                user=user,
                create_user=create,
                member=member,
            )
        except ApplyError as exc:
            raise ValidationError({"detail": str(exc)}) from exc
        account.refresh_from_db()
        return Response(ExternalAccountSerializer(account, context=self.get_serializer_context()).data)

    @action(detail=True, methods=["post"])
    def invite(self, request, pk=None):
        """Konto aktivieren und die Einladung (Link zum Passwort-Setzen) per E-Mail senden."""
        account = self.get_object()
        user = account.user
        if user is None or not account.approved_at:
            raise ValidationError({"detail": "Erst Rechte freigeben und ein Konto verknüpfen."})
        if not account.is_active_source:
            raise ValidationError({"detail": "Das Konto ist in MP-FEUER gesperrt."})
        if not user.email:
            raise ValidationError({"detail": "Für die Einladung wird eine E-Mail-Adresse benötigt."})
        if not user.is_active:
            user.is_active = True
            user.save(update_fields=["is_active"])
        from users.api_views import send_password_reset

        send_password_reset(user.email)
        return Response(ExternalAccountSerializer(account, context=self.get_serializer_context()).data)

    @action(detail=True, methods=["post"])
    def revoke(self, request, pk=None):
        """Freigabe zurückziehen: Rollen aus MP-FEUER sofort entziehen (das Konto selbst bleibt)."""
        account = self.get_object()
        account.approved_rights = {}
        account.approved_at = None
        account.approved_by = None
        account.save(update_fields=["approved_rights", "approved_at", "approved_by", "updated_at"])
        enforce(account)
        return Response(ExternalAccountSerializer(account, context=self.get_serializer_context()).data)
