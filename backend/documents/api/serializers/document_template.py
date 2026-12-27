from pathlib import Path

from rest_framework import serializers

from documents.models import DocumentTemplate
from documents.services.checking import TemplateProblem, check_operation_template, check_template
from documents.services.formats import format_of_name
from documents.services.generation import MAX_MEMBERS
from documents.services.placeholders import extra_definitions
from jf_manager_backend.upload_safety import validate_upload


class DocumentTemplateSerializer(serializers.ModelSerializer):
    can_change = serializers.SerializerMethodField()
    can_delete = serializers.SerializerMethodField()

    class Meta:
        model = DocumentTemplate
        fields = [
            "id",
            "name",
            "description",
            "kind",
            "department",
            "file",
            "original_filename",
            "is_active",
            "updated_at",
            "can_change",
            "can_delete",
        ]
        read_only_fields = ["id", "original_filename", "updated_at"]
        # Files are only delivered by the download action, which checks the rights again.
        extra_kwargs = {"file": {"write_only": True}}

    def _allowed(self, template, action):
        view = self.context["view"]
        return view._has_right_in_department(
            self.context["request"].user, f"documents.{action}_documenttemplate", template.department_id
        )

    def get_can_change(self, template) -> bool:
        return self._allowed(template, "change")

    def get_can_delete(self, template) -> bool:
        return self._allowed(template, "delete")

    def validate_file(self, upload):
        if format_of_name(upload.name) is None:
            raise serializers.ValidationError(
                "Bitte eine Datei im Format DOCX (Word) oder PPTX (PowerPoint) hochladen."
            )
        validate_upload(upload, presentations=True)
        return upload

    def validate(self, attrs):
        upload = attrs.get("file")
        moved = "department" in attrs and self.instance and attrs["department"] != self.instance.department
        kind = attrs.get("kind") or getattr(self.instance, "kind", DocumentTemplate.Kind.MEMBER)
        changed = self.instance is not None and kind != self.instance.kind
        if upload is None and not moved and not changed:
            return attrs
        # A template that moves to another department may lose its additional fields; each kind has its own.
        source = upload or self.instance.file
        source.open("rb")
        content = source.read()
        if upload is None:
            source.close()
        else:
            source.seek(0)
        department = attrs["department"] if "department" in attrs else getattr(self.instance, "department", None)
        definitions = extra_definitions(department.pk if department else None)
        try:
            if kind == DocumentTemplate.Kind.OPERATION:
                check_operation_template(content)
            else:
                check_template(content, definitions.values_list("key", flat=True))
        except TemplateProblem as problem:
            raise serializers.ValidationError({"file": problem.messages}) from problem
        if upload is not None:
            attrs["original_filename"] = Path(upload.name).name[:255]
        return attrs


class GenerateDocumentSerializer(serializers.Serializer):
    member_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        allow_empty=False,
        max_length=MAX_MEMBERS,
        error_messages={
            "empty": "Bitte mindestens ein Mitglied auswählen.",
            "max_length": f"Höchstens {MAX_MEMBERS} Mitglieder auf einmal.",
        },
    )
