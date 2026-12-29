from django.http import HttpResponse
from django.utils import timezone
from django.utils.http import content_disposition_header
from django.utils.text import get_valid_filename
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from departments.mixins import DepartmentScopeViewSetMixin
from documents.api.permissions import DocumentTemplatePermissions
from documents.api.serializers import DocumentTemplateSerializer, GenerateDocumentSerializer
from documents.models import DocumentTemplate
from documents.services.checking import TemplateProblem, check_template
from documents.services.context import MissingEntries, MissingRights, build_contexts, exportable_members
from documents.services.formats import FORMATS, format_of_name
from documents.services.generation import generate
from documents.services.placeholders import catalog, extra_definitions
from documents.services.samples import SAMPLES, build_sample
from jf_manager_backend.export_audit import ExportAuditMixin
from jf_manager_backend.mixins import BasePermissionedViewSet
from jf_manager_backend.renderers import PassthroughRenderer
from users.step_up import StepUpForExports

BINARY = {(200, entry.content_type): OpenApiTypes.BINARY for entry in FORMATS.values()}


def _file_response(content, filename):
    response = HttpResponse(content, content_type=format_of_name(filename).content_type)
    response["Content-Disposition"] = content_disposition_header(True, filename)
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@extend_schema_view(
    list=extend_schema(summary="Document templates of the own departments and the organisation"),
    create=extend_schema(summary="Upload a document template (DOCX or PPTX with placeholders)"),
)
class DocumentTemplateViewSet(
    ExportAuditMixin, DepartmentScopeViewSetMixin, BasePermissionedViewSet, viewsets.ModelViewSet
):
    queryset = DocumentTemplate.objects.select_related("department")
    serializer_class = DocumentTemplateSerializer
    # Own permission class: generating needs export rights instead of "add" (POST).
    permission_classes = [IsAuthenticated, DocumentTemplatePermissions, StepUpForExports]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    # No "department" filter: the scope mixin reads ?department= and keeps organisation templates.
    filterset_fields = ["is_active"]
    search_fields = ["name", "description"]
    include_central_records = True
    audited_export_actions = ("generate",)

    def perform_create(self, serializer):
        self._validate_target_department(serializer)
        serializer.save(created_by=self.request.user)

    def perform_update(self, serializer):
        self._validate_target_department(serializer)
        serializer.save()

    @extend_schema(summary="Download the template file", responses=BINARY)
    @action(detail=True, methods=["get"], renderer_classes=[PassthroughRenderer])
    def download(self, request, pk=None):
        template = self.get_object()
        with template.file.open("rb") as stream:
            return _file_response(stream.read(), template.original_filename)

    @extend_schema(summary="Placeholders that templates may use")
    @action(detail=False, methods=["get"])
    def placeholders(self, request):
        user = request.user
        department_id = self._resolve_requested_department(user)
        if department_id is not None or self._user_is_org_wide(user):
            return Response(catalog(extra_definitions(department_id)))
        own = set(self._user_department_ids(user))
        definitions = [entry for entry in extra_definitions(None) if entry.department_id in own | {None}]
        return Response(catalog(definitions))

    @extend_schema(
        summary="Example template",
        parameters=[OpenApiParameter("kind", OpenApiTypes.STR, enum=list(SAMPLES))],
        responses=BINARY,
    )
    @action(detail=False, methods=["get"], renderer_classes=[PassthroughRenderer])
    def sample(self, request):
        kind = request.query_params.get("kind", "letter")
        if kind not in SAMPLES:
            raise NotFound("Diese Beispielvorlage gibt es nicht.")
        department_id = self._resolve_requested_department(request.user)
        extra_fields = extra_definitions(department_id)
        if department_id is None:
            # Only these work in every department the template may be uploaded to.
            extra_fields = extra_fields.filter(department=None)
        return _file_response(build_sample(kind, extra_fields), SAMPLES[kind].filename)

    @extend_schema(
        summary="Fill the template for the selected members",
        description=(
            "One file in the format of the template with a copy per member. Needs the export right for every member, a fresh "
            "confirmation and the right to every field the template uses; each call is audited. "
            "Fields only the template knows (custom_fields) come from shared_values or member_values."
        ),
        request=GenerateDocumentSerializer,
        responses=BINARY,
    )
    @action(detail=True, methods=["post"], renderer_classes=[PassthroughRenderer])
    def generate(self, request, pk=None):
        template = self.get_object()
        if not template.is_active:
            raise ValidationError({"detail": "Diese Vorlage ist nicht aktiv."})
        data = GenerateDocumentSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        members = exportable_members(request.user, data.validated_data["member_ids"])
        if members is None:
            raise PermissionDenied("Mindestens ein ausgewähltes Mitglied fehlt oder darf nicht exportiert werden.")
        self.export_department_ids = sorted({d.pk for member in members for d in member.departments.all()})
        with template.file.open("rb") as stream:
            content = stream.read()
        try:
            # Again, because additional fields may have been removed since the upload.
            usage = check_template(content, extra_definitions(template.department_id).values_list("key", flat=True))
            contexts = build_contexts(
                request,
                members,
                usage,
                shared=data.validated_data["shared_values"],
                individual=data.validated_data["member_values"],
            )
        except TemplateProblem as problem:
            raise ValidationError({"detail": " ".join(problem.messages)}) from problem
        except MissingEntries as missing:
            raise ValidationError(
                {
                    "detail": f"Für diese Felder der Vorlage fehlt eine Angabe: {', '.join(missing.keys)}. "
                    "Wurde die Vorlage gerade geändert, öffne dieses Fenster bitte neu."
                }
            ) from missing
        except MissingRights as missing:
            raise PermissionDenied(
                f"Die Vorlage nutzt Angaben, die du nicht sehen darfst: {', '.join(missing.labels)}."
            ) from missing
        extension = format_of_name(template.file.name).extension
        filename = f"{get_valid_filename(template.name)}_{timezone.localdate().isoformat()}{extension}"
        return _file_response(generate(content, contexts), filename)
