"""Serializers for LibraryBlock, LibraryBlockCategory, LibraryBlockTag."""

from django.db import transaction
from rest_framework import serializers

from jf_manager_backend.html_safety import SanitizedHTMLField
from training.api.permissions import holds_library_permission_in_department
from training.library import MATERIAL_LIMIT, replace_materials
from training.models import LibraryBlock, LibraryBlockCategory, LibraryBlockMaterial, LibraryBlockTag, TrainingMedia

from .material import MaterialSerializer


class LibraryBlockCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = LibraryBlockCategory
        fields = ["id", "name", "color", "icon"]


class LibraryBlockTagSerializer(serializers.ModelSerializer):
    class Meta:
        model = LibraryBlockTag
        fields = ["id", "name"]


class TrainingMediaSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()

    class Meta:
        model = TrainingMedia
        fields = ["id", "url", "original_filename", "created_at"]

    def get_url(self, obj):
        if obj.file:
            return obj.url
        return obj.url


class LibraryMaterialSerializer(MaterialSerializer):
    """Same rows as a planned block; department items are stored as free text (see training.library)."""

    class Meta(MaterialSerializer.Meta):
        model = LibraryBlockMaterial


class LibraryBlockListSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    category_color = serializers.CharField(source="category.color", read_only=True)
    tags = LibraryBlockTagSerializer(many=True, read_only=True)
    usage_count = serializers.IntegerField(read_only=True, default=0)
    last_used_date = serializers.DateField(read_only=True, allow_null=True, default=None)
    media_count = serializers.IntegerField(read_only=True, default=0)
    material_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = LibraryBlock
        fields = [
            "id",
            "export_uuid",
            "title",
            "description",
            "default_duration_minutes",
            "category",
            "category_name",
            "category_color",
            "tags",
            "color",
            "is_public",
            "source_instance_url",
            "created_at",
            "usage_count",
            "last_used_date",
            "media_count",
            "material_count",
        ]


class LibraryBlockDetailSerializer(serializers.ModelSerializer):
    content = SanitizedHTMLField(required=False, allow_blank=True)
    category = LibraryBlockCategorySerializer(read_only=True)
    category_id = serializers.PrimaryKeyRelatedField(
        queryset=LibraryBlockCategory.objects.all(),
        source="category",
        write_only=True,
        allow_null=True,
        required=False,
    )
    tags = LibraryBlockTagSerializer(many=True, read_only=True)
    tag_ids = serializers.PrimaryKeyRelatedField(
        queryset=LibraryBlockTag.objects.all(),
        source="tags",
        write_only=True,
        many=True,
        required=False,
    )
    media = serializers.SerializerMethodField()
    materials = LibraryMaterialSerializer(many=True, required=False)
    usage_count = serializers.IntegerField(read_only=True, default=0)
    last_used_date = serializers.DateField(read_only=True, allow_null=True, default=None)
    can_edit = serializers.SerializerMethodField()

    class Meta:
        model = LibraryBlock
        fields = [
            "id",
            "export_uuid",
            "title",
            "description",
            "content",
            "learning_objective",
            "safety_notes",
            "materials",
            "default_duration_minutes",
            "category",
            "category_id",
            "tags",
            "tag_ids",
            "color",
            "nextcloud_folder_url",
            "is_public",
            "source_instance_url",
            "created_by",
            "created_at",
            "updated_at",
            "media",
            "usage_count",
            "last_used_date",
            "can_edit",
        ]
        read_only_fields = ["export_uuid", "created_by", "created_at", "updated_at"]

    def get_can_edit(self, obj):
        """Same rule as CanManageLibrary: global editors, otherwise the block's author."""
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if user is None or not user.is_authenticated:
            return False
        if user.has_perm("training.can_manage_library"):
            return True
        return obj.created_by_id == user.pk and holds_library_permission_in_department(user)

    def validate_materials(self, value):
        if len(value) > MATERIAL_LIMIT:
            raise serializers.ValidationError(f"Höchstens {MATERIAL_LIMIT} Materialpositionen je Baustein.")
        return value

    def get_media(self, obj):
        from django.contrib.contenttypes.models import ContentType

        ct = ContentType.objects.get_for_model(obj)
        qs = TrainingMedia.objects.filter(content_type=ct, object_id=obj.pk)
        return TrainingMediaSerializer(qs, many=True, context=self.context).data

    @transaction.atomic
    def update(self, instance, validated_data):
        tags = validated_data.pop("tags", None)
        materials = validated_data.pop("materials", None)
        instance = super().update(instance, validated_data)
        if tags is not None:
            instance.tags.set(tags)
        if materials is not None:
            replace_materials(instance, materials)
        return instance

    @transaction.atomic
    def create(self, validated_data):
        tags = validated_data.pop("tags", [])
        materials = validated_data.pop("materials", [])
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            validated_data["created_by"] = request.user
        instance = super().create(validated_data)
        instance.tags.set(tags)
        replace_materials(instance, materials)
        return instance


class LibraryBlockExportSerializer(serializers.ModelSerializer):
    """Federation-ready export format."""

    content = SanitizedHTMLField(read_only=True)
    category = serializers.CharField(source="category.name", default=None)
    tags = serializers.SerializerMethodField()
    media = serializers.SerializerMethodField()

    class Meta:
        model = LibraryBlock
        fields = [
            "export_uuid",
            "title",
            "description",
            "content",
            "default_duration_minutes",
            "category",
            "tags",
            "color",
            "nextcloud_folder_url",
            "learning_objective",
            "safety_notes",
            "materials",
            "media",
        ]

    materials = serializers.SerializerMethodField()

    def get_materials(self, obj):
        # Inventory ids are local to an installation; only name and quantity travel.
        return [{"label": row.label, "quantity": row.quantity} for row in obj.materials.all()]

    def get_tags(self, obj):
        return list(obj.tags.values_list("name", flat=True))

    def get_media(self, obj):
        from django.contrib.contenttypes.models import ContentType

        ct = ContentType.objects.get_for_model(obj)
        qs = TrainingMedia.objects.filter(content_type=ct, object_id=obj.pk)
        request = self.context.get("request")
        return [
            {
                "original_filename": m.original_filename,
                "url": request.build_absolute_uri(m.url) if (request and m.file) else m.url,
            }
            for m in qs
        ]
