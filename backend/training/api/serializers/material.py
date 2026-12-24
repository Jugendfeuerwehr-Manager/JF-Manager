"""Material need rows shared by planned blocks and library blocks."""

from rest_framework import serializers

from inventory.models import Item, ItemVariant
from training.models import TrainingBlockMaterial


class MaterialSerializer(serializers.ModelSerializer):
    """Item/variant need with quantity, or free text. Never books stock."""

    item = serializers.PrimaryKeyRelatedField(queryset=Item.objects.all(), allow_null=True, required=False)
    variant = serializers.PrimaryKeyRelatedField(
        queryset=ItemVariant.objects.select_related("parent_item"), allow_null=True, required=False
    )
    quantity = serializers.IntegerField(min_value=1, max_value=100000, default=1)
    label = serializers.CharField(max_length=200, required=False, allow_blank=True)

    class Meta:
        model = TrainingBlockMaterial
        fields = ["id", "item", "variant", "quantity", "label"]
        read_only_fields = ["id"]

    def validate(self, attrs):
        item, variant = attrs.get("item"), attrs.get("variant")
        if variant is not None:
            if item is not None and variant.parent_item_id != item.pk:
                raise serializers.ValidationError({"variant": "Die Variante gehört zu einem anderen Artikel."})
            attrs["item"] = item = variant.parent_item
        label = (attrs.get("label") or "").strip()
        if not label:
            label = str(variant) if variant is not None else (item.name if item is not None else "")
        if not label:
            raise serializers.ValidationError({"label": "Artikel wählen oder Bezeichnung angeben."})
        attrs["label"] = label
        return attrs
