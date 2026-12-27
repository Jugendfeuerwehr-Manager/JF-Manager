from django.conf import settings
from django.contrib.auth import get_user_model, update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import filters, mixins, status, viewsets
from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from departments.mixins import DepartmentScopeViewSetMixin
from jf_manager_backend.email_backend import default_from_email
from orders.notifications.template_service import TemplateRenderer
from users.people import person_accounts

from .api_serializers import (
    PasswordChangeSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    UserInfoSerializer,
    UserSerializer,
)
from .auth_security import PasswordActionThrottle
from .tokens import password_reset_token

User = get_user_model()


def _send_external_auth_password_info(user):
    """Send an explanatory email when an externally-managed user attempts a password action."""
    if not user.email:
        return

    auth_source = getattr(user, "auth_source", "local")

    auth_source_label = {"ldap": "LDAP / Active Directory", "oidc": "OIDC / Single Sign-On"}.get(
        auth_source, auth_source.upper()
    )

    provider_name = ""
    issuer_url = ""

    if auth_source == "oidc":
        try:
            from settings_manager.models import OIDCConfig

            config = OIDCConfig.get_or_create_default()
            if config:
                provider_name = config.provider_name or ""
                issuer_url = config.issuer_url or ""
        except Exception:
            pass

    context = {
        "user": user,
        "auth_source_label": auth_source_label,
        "provider_name": provider_name,
        "issuer_url": issuer_url,
    }

    subject, html_message, plain_message = TemplateRenderer.render_email_content("ext_auth_pw_info", context)

    send_mail(
        subject,
        plain_message,
        default_from_email(),
        [user.email],
        html_message=html_message,
        fail_silently=True,
    )


def send_password_reset(email):
    """Mail a reset link to an active local account with this address (no answer either way)."""
    try:
        user = User.objects.get(email__iexact=email, is_active=True)

        # External users cannot reset their password in JF-Manager
        if getattr(user, "auth_source", "local") != "local":
            _send_external_auth_password_info(user)
            # Return generic success so the source is not leaked
        else:
            # Generate token and uid
            token = password_reset_token.make_token(user)
            uid = urlsafe_base64_encode(force_bytes(user.pk))

            # Build reset URL (frontend URL)
            reset_url = f"{settings.FRONTEND_URL}/reset-password/{uid}/{token}/"

            # Send email
            context = {"user": user, "reset_url": reset_url}

            subject, html_message, plain_message = TemplateRenderer.render_email_content("password_reset", context)

            send_mail(
                subject,
                plain_message,
                default_from_email(),
                [user.email],
                html_message=html_message,
                fail_silently=False,
            )
    except (User.DoesNotExist, User.MultipleObjectsReturned):
        # Don't reveal that user doesn't exist
        pass


@extend_schema_view(
    list=extend_schema(
        summary="List colleagues",
        description="Accounts sharing a department with the caller (all staff for organisation-wide scope).",
    ),
    retrieve=extend_schema(summary="Get user details", description="Get detailed information about a specific user"),
    update=extend_schema(summary="Update user", description="Update user information"),
    partial_update=extend_schema(summary="Partially update user", description="Update specific user fields"),
)
class UserViewSet(
    DepartmentScopeViewSetMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    queryset = User.objects.prefetch_related(
        "groups",
        "user_permissions",
        "department_roles",
        "department_roles__groups",
        "department_roles__groups__permissions",
        "department_roles__department",
    )
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    # Person pickers ask for is_active=true (UX-02.1); without a filterset the parameter was ignored.
    filterset_fields = ["is_active"]
    search_fields = ["username", "email", "first_name", "last_name"]
    ordering_fields = ["username", "email", "date_joined"]
    ordering = ["username"]

    # Accounts are scoped through their role assignments: a colleague is visible
    # only when they share a department with the caller. Portal accounts are
    # parents/members, not colleagues, and stay hidden; account administration
    # uses the admin endpoints instead.
    department_field = "department_roles__department"

    def get_queryset(self):
        scoped = super().get_queryset().exclude(account_kind=User.AccountKind.PORTAL)
        own = User.objects.filter(pk=self.request.user.pk)
        # django-guardian's AnonymousUser is a system account, never a person to pick.
        return person_accounts((scoped | own).distinct(), active_only=False)

    # Allow POST so custom POST actions (e.g. request_password_reset, reset_password,
    # change_password) are reachable while still avoiding DELETE/PUT
    http_method_names = ["get", "patch", "post", "head", "options"]  # No delete or full update

    def get_throttles(self):
        if self.action in {"request_password_reset", "reset_password", "change_password"}:
            return [PasswordActionThrottle()]
        return super().get_throttles()

    def partial_update(self, request, *args, **kwargs):
        if str(kwargs.get("pk")) != str(request.user.pk):
            raise PermissionDenied("Sie können hier nur Ihr eigenes Profil bearbeiten.")
        return super().partial_update(request, *args, **kwargs)

    def get_serializer_class(self):
        if self.action in ["me", "update", "partial_update"] or (
            self.action == "retrieve" and str(self.kwargs.get("pk")) == str(self.request.user.pk)
        ):
            return UserInfoSerializer
        return UserSerializer

    @extend_schema(
        summary="Get or update current user info",
        description="GET: current user information. PATCH: update current user profile fields.",
    )
    @action(detail=False, methods=["get", "patch"])
    def me(self, request):
        """Get or partially update current user information"""
        if request.method == "PATCH":
            serializer = self.get_serializer(
                request.user, data=request.data, partial=True, context={"request": request}
            )
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(serializer.data)
        serializer = self.get_serializer(request.user, context={"request": request})
        return Response(serializer.data)

    @extend_schema(
        summary="Request password reset",
        description="Request a password reset email. If the email exists, a reset link will be sent.",
        request=PasswordResetRequestSerializer,
        responses={200: {"description": "Password reset email sent if user exists"}},
    )
    @action(detail=False, methods=["post"], permission_classes=[AllowAny])
    def request_password_reset(self, request):
        """
        Request password reset by email.
        Returns success even if email doesn't exist (security best practice).
        """
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"]
        # Lookup and mail happen in the worker when one runs, so the response time
        # does not reveal whether an account exists.
        if getattr(settings, "RQ_QUEUES", None):
            from users.tasks import send_password_reset_job

            send_password_reset_job.delay(email)
        else:
            send_password_reset(email)

        # Always return success for security
        return Response(
            {"message": "If an account exists with this email, you will receive password reset instructions."},
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        summary="Confirm password reset",
        description="Reset password using token from email",
        request=PasswordResetConfirmSerializer,
        responses={
            200: {"description": "Password successfully reset"},
            400: {"description": "Invalid token or passwords do not match"},
        },
    )
    @action(detail=False, methods=["post"], permission_classes=[AllowAny])
    @transaction.atomic
    def reset_password(self, request):
        """Reset password using token from email"""
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            # Decode user ID
            uid = force_str(urlsafe_base64_decode(serializer.validated_data["uid"]))
            user = User.objects.select_for_update().get(pk=uid, is_active=True)

            # External users cannot reset their password in JF-Manager
            if getattr(user, "auth_source", "local") != "local":
                return Response(
                    {
                        "error": "Dieses Konto wird extern verwaltet. Das Passwort kann nicht über JF-Manager zurückgesetzt werden."
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Verify token
            if not password_reset_token.check_token(user, serializer.validated_data["token"]):
                return Response(
                    {"error": "Der Link ist ungültig oder abgelaufen. Bitte fordere einen neuen an."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            try:
                validate_password(serializer.validated_data["new_password"], user=user)
            except ValidationError as exc:
                return Response({"new_password": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
            # Set new password; the token becomes invalid immediately.
            user.set_password(serializer.validated_data["new_password"])
            user.save()

            return Response({"message": "Password has been reset successfully."}, status=status.HTTP_200_OK)

        except (TypeError, ValueError, OverflowError, User.DoesNotExist):
            return Response(
                {"error": "Der Link ist ungültig. Bitte fordere einen neuen an."}, status=status.HTTP_400_BAD_REQUEST
            )

    @extend_schema(
        summary="Change password",
        description="Change password for authenticated user",
        request=PasswordChangeSerializer,
        responses={
            200: {"description": "Password successfully changed"},
            400: {"description": "Invalid old password or passwords do not match"},
        },
    )
    @action(detail=False, methods=["post"], permission_classes=[IsAuthenticated])
    def change_password(self, request):
        """Change password for logged in user"""
        # External users cannot change their password in JF-Manager.
        # Fail silently and send an explanatory email.
        if getattr(request.user, "auth_source", "local") != "local":
            _send_external_auth_password_info(request.user)
            return Response({"message": "Password has been changed successfully."}, status=status.HTTP_200_OK)

        serializer = PasswordChangeSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)

        # Set new password
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save()
        # Keep this browser signed in; every other session ends with the old hash.
        if isinstance(request.successful_authenticator, SessionAuthentication):
            update_session_auth_hash(request._request, request.user)

        return Response({"message": "Password has been changed successfully."}, status=status.HTTP_200_OK)
