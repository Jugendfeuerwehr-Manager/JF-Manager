from rest_framework import serializers

from inventory.models import Transaction
from stocktaking.models import StockCount, StockCountLine


def person(user) -> str | None:
    return str(user) if user else None


def variant_label(variant) -> str:
    if variant is None:
        return ""
    values = [str(value) for value in (variant.variant_attributes or {}).values() if value not in (None, "")]
    return " / ".join(values) or variant.sku or f"Variante {variant.pk}"


class StockCountSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True, default=None)
    created_by_name = serializers.SerializerMethodField()
    closed_by_name = serializers.SerializerMethodField()

    class Meta:
        model = StockCount
        fields = [
            "id",
            "title",
            "department",
            "department_name",
            "status",
            "blind",
            "note",
            "created_at",
            "created_by_name",
            "closed_at",
            "closed_by_name",
        ]
        read_only_fields = fields

    def get_created_by_name(self, obj):
        return person(obj.created_by)

    def get_closed_by_name(self, obj):
        return person(obj.closed_by)


class StockCountCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200)
    department = serializers.IntegerField(allow_null=True, required=False, default=None)
    blind = serializers.BooleanField(default=True)
    note = serializers.CharField(allow_blank=True, required=False, default="")
    location_ids = serializers.ListField(child=serializers.IntegerField(), required=False, default=list)

    def validate_title(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Bitte einen Titel angeben.")
        return value


class RecordSerializer(serializers.Serializer):
    location = serializers.IntegerField()
    item = serializers.IntegerField(allow_null=True, required=False, default=None)
    item_variant = serializers.IntegerField(allow_null=True, required=False, default=None)
    delta = serializers.IntegerField(allow_null=True, required=False, default=None, min_value=-999, max_value=999)
    quantity = serializers.IntegerField(allow_null=True, required=False, default=None, min_value=0, max_value=99999)
    key = serializers.CharField(max_length=64, allow_blank=True, required=False, default="")


class ReviewStatusSerializer(serializers.Serializer):
    review_status = serializers.ChoiceField(choices=StockCountLine.ReviewStatus.choices)


class ResolveSerializer(serializers.Serializer):
    resolution = serializers.ChoiceField(choices=StockCountLine.Resolution.choices, allow_blank=True)
    discard_reason = serializers.ChoiceField(choices=Transaction.DISCARD_REASONS, allow_blank=True, required=False)
    member = serializers.IntegerField(allow_null=True, required=False, default=None)
    location = serializers.IntegerField(allow_null=True, required=False, default=None)
    note = serializers.CharField(allow_blank=True, required=False, default="", max_length=500)


class AssignSerializer(serializers.Serializer):
    take_over = serializers.BooleanField()


def position_data(position, *, revealed: bool) -> dict:
    line = position.line
    article = position.article
    return {
        "key": "-".join(str(part or 0) for part in position.key),
        "line": line.pk if line else None,
        "location": position.location.pk,
        "location_name": position.location.name,
        "item": article.pk,
        "item_name": article.name or str(article),
        "item_variant": position.item_variant.pk if position.item_variant else None,
        "variant_label": variant_label(position.item_variant),
        "category_name": article.category.name if article.category_id else "",
        "counted": position.counted,
        "expected": position.expected if revealed else None,
        "difference": position.difference if revealed else None,
        "revealed": revealed,
        "counted_by_name": person(line.counted_by) if line else None,
        "counted_at": line.counted_at if line else None,
        "review_status": line.review_status if line else StockCountLine.ReviewStatus.OPEN,
        "resolution": line.resolution if line else "",
        "discard_reason": line.discard_reason if line else "",
        "resolution_member": line.resolution_member_id if line else None,
        "resolution_member_name": (
            f"{line.resolution_member.name} {line.resolution_member.lastname}"
            if line and line.resolution_member
            else None
        ),
        "resolution_location": line.resolution_location_id if line else None,
        "resolution_location_name": line.resolution_location.name if line and line.resolution_location else None,
        "resolution_note": line.resolution_note if line else "",
        "suggestions": position.suggestions if revealed else [],
    }
