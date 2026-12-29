from pathlib import Path

from rest_framework import serializers

from documents.models import DocumentTemplate
from documents.services.checking import TemplateProblem, check_template
from documents.services.formats import format_of_name
from documents.services.generation import MAX_MEMBERS
from documents.services.placeholders import extra_definitions
from jf_manager_backend.upload_safety import validate_upload

MAX_ENTRY_LENGTH = 1000


class DocumentTemplateSerializer(serializers.ModelSerializer):
    can_change = serializers.SerializerMethodField()
    can_delete = serializers.SerializerMethodField()

    class Meta:
        model = DocumentTemplate
        fields = [
            "id",
            "name",
            "description",
            "department",
            "file",
            "original_filename",
            "custom_fields",
            "is_active",
            "updated_at",
            "can_change",
            "can_delete",
        ]
        read_only_fields = ["id", "original_filename", "custom_fields", "updated_at"]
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
        if upload is None and not moved:
            return attrs
        # A template that moves to another department may lose its additional fields.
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
            usage = check_template(content, definitions.values_list("key", flat=True))
        except TemplateProblem as problem:
            raise serializers.ValidationError({"file": problem.messages}) from problem
        attrs["custom_fields"] = usage.custom_fields
        if upload is not None:
            attrs["original_filename"] = Path(upload.name).name[:255]
        return attrs


class EntriesField(serializers.DictField):
    """What the user entered for the template's own fields, by field name."""

    child = serializers.CharField(allow_blank=True, max_length=MAX_ENTRY_LENGTH, trim_whitespace=False)

    def run_child_validation(self, data):
        try:
            return super().run_child_validation(data)
        except serializers.ValidationError as error:
            raise serializers.ValidationError(
                f"Eigene Felder nehmen nur Text mit höchstens {MAX_ENTRY_LENGTH} Zeichen auf."
            ) from error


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
    shared_values = EntriesField(default=dict, help_text="Own fields with the same content for everyone.")
    member_values = serializers.DictField(
        child=EntriesField(), default=dict, help_text="Own fields per member id; they win over shared_values."
    )

    def validate_member_values(self, value):
        if not all(key.isdecimal() for key in value):
            raise serializers.ValidationError("Die Angaben je Mitglied brauchen die Nummer des Mitglieds.")
        return {int(key): entries for key, entries in value.items()}
