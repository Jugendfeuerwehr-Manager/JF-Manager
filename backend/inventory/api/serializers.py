from rest_framework import serializers

from inventory.models import (
    Category,
    Item,
    ItemVariant,
    Stock,
    StorageLocation,
    Transaction,
)

from .access import (
    can_hand_out_central_item,
    can_manage_department,
    is_location_allowed_for_item_department,
    is_org_wide_user,
)


class CategorySerializer(serializers.ModelSerializer):
    item_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Category
        fields = ["id", "name", "schema", "item_count"]


class ItemVariantSerializer(serializers.ModelSerializer):
    parent_item_name = serializers.CharField(source="parent_item.name", read_only=True)
    category_id = serializers.IntegerField(source="parent_item.category_id", read_only=True)
    category_name = serializers.CharField(source="parent_item.category.name", read_only=True)
    total_stock = serializers.IntegerField(read_only=True)

    class Meta:
        model = ItemVariant
        fields = [
            "id",
            "parent_item",
            "parent_item_name",
            "category_id",
            "category_name",
            "sku",
            "variant_attributes",
            "total_stock",
        ]

    def validate(self, attrs):
        attrs = super().validate(attrs)
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if not user or getattr(request, "method", "GET") in ("GET", "HEAD", "OPTIONS"):
            return attrs

        parent_item = attrs.get("parent_item", getattr(self.instance, "parent_item", None))
        permission = "inventory.change_itemvariant" if self.instance else "inventory.add_itemvariant"
        if parent_item is None or not can_manage_department(user, parent_item.department_id, permission):
            raise serializers.ValidationError({"parent_item": "Keine Schreibberechtigung für diesen Artikel."})
        return attrs


class ItemVariantBulkCreateSerializer(serializers.Serializer):
    """Create one variant per value of a single attribute, e.g. all sizes S-XXXL."""

    MAX_VALUES = 100

    parent_item = serializers.PrimaryKeyRelatedField(queryset=Item.objects.all())
    attribute = serializers.CharField(max_length=50)
    values = serializers.ListField(child=serializers.CharField(max_length=50, allow_blank=True), allow_empty=False)

    def validate_attribute(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Attributname darf nicht leer sein.")
        return value

    def validate_values(self, values):
        cleaned = []
        seen = set()
        for raw in values:
            value = raw.strip()
            if value and value.casefold() not in seen:
                seen.add(value.casefold())
                cleaned.append(value)
        if not cleaned:
            raise serializers.ValidationError("Mindestens ein Wert ist erforderlich.")
        if len(cleaned) > self.MAX_VALUES:
            raise serializers.ValidationError(f"Höchstens {self.MAX_VALUES} Werte pro Vorgang.")
        return cleaned

    def validate(self, attrs):
        attrs = super().validate(attrs)
        user = getattr(self.context.get("request"), "user", None)
        parent_item = attrs["parent_item"]
        if not user or not can_manage_department(user, parent_item.department_id, "inventory.add_itemvariant"):
            raise serializers.ValidationError({"parent_item": "Keine Schreibberechtigung für diesen Artikel."})
        return attrs


class ItemSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    total_stock = serializers.IntegerField(read_only=True)
    variants = ItemVariantSerializer(many=True, read_only=True)

    class Meta:
        model = Item
        fields = [
            "id",
            "name",
            "category",
            "category_name",
            "base_unit",
            "attributes",
            "is_variant_parent",
            "is_standard_item",
            # legacy fields (kept for backward compat of forms)
            "size",
            "identifier1",
            "identifier2",
            "rented_by",
            "department",
            "total_stock",
            "variants",
        ]

    def validate(self, attrs):
        attrs = super().validate(attrs)

        request = self.context.get("request")
        user = getattr(request, "user", None)
        if not user or getattr(request, "method", "GET") in ("GET", "HEAD", "OPTIONS"):
            return attrs

        department = attrs.get("department", getattr(self.instance, "department", None))
        department_id = getattr(department, "id", None)

        permission = "inventory.change_item" if self.instance else "inventory.add_item"
        if not can_manage_department(user, department_id, permission):
            raise serializers.ValidationError(
                {"department": "Artikel dürfen nur in der eigenen Abteilung verwaltet werden."}
            )

        rented_by = attrs.get("rented_by", getattr(self.instance, "rented_by", None))
        if (
            rented_by is not None
            and department_id is not None
            and not rented_by.departments.filter(pk=department_id).exists()
        ):
            raise serializers.ValidationError({"rented_by": "Das Mitglied gehört nicht zur Artikelabteilung."})

        return attrs


class StorageLocationSerializer(serializers.ModelSerializer):
    parent_name = serializers.CharField(source="parent.name", read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True, default=None)
    full_path = serializers.SerializerMethodField()
    shared_with_names = serializers.SerializerMethodField()

    class Meta:
        model = StorageLocation
        fields = [
            "id",
            "name",
            "parent",
            "parent_name",
            "is_member",
            "member",
            "department",
            "department_name",
            "shared_with",
            "shared_with_names",
            "full_path",
        ]
        extra_kwargs = {"shared_with": {"required": False}}

    def get_full_path(self, obj):  # pragma: no cover - simple helper
        return obj.get_full_path()

    def get_shared_with_names(self, obj) -> list[str]:
        return sorted(department.name for department in obj.shared_with.all())

    def validate(self, attrs):
        attrs = super().validate(attrs)

        request = self.context.get("request")
        user = getattr(request, "user", None)
        if not user or getattr(request, "method", "GET") in ("GET", "HEAD", "OPTIONS"):
            return attrs

        department = attrs.get("department", getattr(self.instance, "department", None))
        department_id = getattr(department, "id", None)

        permission = "inventory.change_storagelocation" if self.instance else "inventory.add_storagelocation"
        if not can_manage_department(user, department_id, permission):
            raise serializers.ValidationError(
                {"department": "Lagerorte dürfen nur in der eigenen Abteilung verwaltet werden."}
            )
        # Handing a location to another owner needs the right in the old owner as well.
        if (
            self.instance is not None
            and self.instance.department_id != department_id
            and not can_manage_department(user, self.instance.department_id, permission)
        ):
            raise serializers.ValidationError(
                {"department": "Diesen Lagerort darf nur seine bisherige Abteilung abgeben."}
            )

        self._validate_shared_with(attrs, department_id)

        parent = attrs.get("parent", getattr(self.instance, "parent", None))
        if parent is not None and parent.department_id != department_id:
            raise serializers.ValidationError({"parent": "Der Elternlagerort gehört zu einem anderen Bereich."})

        member = attrs.get("member", getattr(self.instance, "member", None))
        if member is not None:
            member_department_ids = set(member.departments.values_list("id", flat=True))
            if department_id not in member_department_ids and (department_id is not None or member_department_ids):
                raise serializers.ValidationError({"member": "Das Mitglied gehört nicht zur Lagerortabteilung."})

        return attrs

    def _validate_shared_with(self, attrs, department_id):
        shared = attrs.get("shared_with")
        if not shared:
            if department_id is None and "shared_with" not in attrs and self.instance is not None:
                # Becoming central: a central location is open to every department anyway.
                attrs["shared_with"] = []
            return
        if department_id is None:
            raise serializers.ValidationError(
                {"shared_with": "Zentrale Lagerorte stehen allen Abteilungen offen; eine Freigabe ist nicht nötig."}
            )
        is_member = attrs.get("is_member", getattr(self.instance, "is_member", False))
        if is_member:
            raise serializers.ValidationError(
                {"shared_with": "Persönliche Lagerorte von Mitgliedern können nicht freigegeben werden."}
            )
        attrs["shared_with"] = [department for department in shared if department.pk != department_id]


class StockSerializer(serializers.ModelSerializer):
    item_name = serializers.CharField(source="item.name", read_only=True, allow_null=True)
    variant_display = serializers.SerializerMethodField()
    location_name = serializers.CharField(source="location.name", read_only=True)
    category_id = serializers.SerializerMethodField()
    category_name = serializers.SerializerMethodField()
    display_name = serializers.SerializerMethodField()

    class Meta:
        model = Stock
        fields = [
            "id",
            "item",
            "item_name",
            "item_variant",
            "variant_display",
            "location",
            "location_name",
            "quantity",
            "category_id",
            "category_name",
            "display_name",
        ]

    def get_variant_display(self, obj):
        if obj.item_variant:
            return str(obj.item_variant)
        return None

    def get_category_id(self, obj):
        category = obj.get_category()
        return category.id if category else None

    def get_category_name(self, obj):
        category = obj.get_category()
        return category.name if category else None

    def get_display_name(self, obj):
        """Returns a unified display name for the stock item"""
        return obj.get_item_name()


class TransactionSerializer(serializers.ModelSerializer):
    item_name = serializers.CharField(source="get_item_name", read_only=True)
    source_name = serializers.SerializerMethodField()
    target_name = serializers.SerializerMethodField()
    user_username = serializers.CharField(source="user.username", read_only=True)
    discard_reason_display = serializers.CharField(source="get_discard_reason_display", read_only=True)

    class Meta:
        model = Transaction
        read_only_fields = ["date", "user", "former_member_name", "reverses"]
        fields = [
            "id",
            "transaction_type",
            "item",
            "item_variant",
            "source",
            "target",
            "quantity",
            "date",
            "note",
            "user",
            "item_name",
            "source_name",
            "target_name",
            "user_username",
            "discard_reason",
            "discard_reason_display",
            "former_member_name",
            "reverses",
        ]

    def get_source_name(self, obj):
        if obj.source:
            return obj.source.name
        if obj.former_member_name:
            return f"[{obj.former_member_name}]"
        return None

    def get_target_name(self, obj):
        if obj.target:
            return obj.target.name
        if obj.former_member_name:
            return f"[{obj.former_member_name}]"
        return None

    def validate(self, attrs):
        """Custom validation for transaction data"""
        request = self.context.get("request")
        user = getattr(request, "user", None)

        transaction_type = attrs.get("transaction_type")
        discard_reason = attrs.get("discard_reason")

        # Validate discard_reason for DISCARD transactions
        if transaction_type == "DISCARD" and not discard_reason:
            raise serializers.ValidationError(
                {"discard_reason": "Aussortierungsgrund ist erforderlich für DISCARD-Transaktionen."}
            )

        if transaction_type != "DISCARD" and discard_reason:
            raise serializers.ValidationError(
                {"discard_reason": "Aussortierungsgrund kann nur bei DISCARD-Transaktionen angegeben werden."}
            )
        if transaction_type == "ADJUST":
            # Corrections come only from a booked stocktaking, never from a free booking.
            raise serializers.ValidationError(
                {"transaction_type": "Inventurkorrekturen entstehen nur beim Buchen einer Inventur."}
            )

        item = attrs.get("item", getattr(self.instance, "item", None))
        item_variant = attrs.get("item_variant", getattr(self.instance, "item_variant", None))
        source = attrs.get("source", getattr(self.instance, "source", None))
        target = attrs.get("target", getattr(self.instance, "target", None))

        item_department_id = None
        if item is not None:
            item_department_id = item.department_id
        elif item_variant is not None:
            item_department_id = item_variant.parent_item.department_id

        if user:
            permission = "inventory.change_transaction" if self.instance else "inventory.add_transaction"
            if item_department_id is None and not self.instance and not can_manage_department(user, None, permission):
                # Departments may hand out central articles to their members, nothing more.
                if not can_hand_out_central_item(user, transaction_type, source, target):
                    raise serializers.ValidationError(
                        {
                            "item": "Zentrale Artikel kann eine Abteilung nur aus zentralen Lagerorten an eigene "
                            "Mitglieder ausgeben und von ihnen zurücknehmen."
                        }
                    )
                return attrs
            if not can_manage_department(user, item_department_id, permission):
                raise serializers.ValidationError(
                    {"item": "Transaktionen sind nur für Artikel der eigenen Abteilung erlaubt."}
                )

            if not is_org_wide_user(user):
                for field_name, location in (("source", source), ("target", target)):
                    if location is None:
                        continue
                    if not is_location_allowed_for_item_department(location, item_department_id):
                        raise serializers.ValidationError(
                            {field_name: "Quelle/Ziel muss zur Artikel-Abteilung gehören."}
                        )

        return attrs

    def create(self, validated_data):
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            validated_data.setdefault("user", request.user)
        return super().create(validated_data)


class BatchLoanLineSerializer(serializers.Serializer):
    item = serializers.PrimaryKeyRelatedField(queryset=Item.objects.all(), required=False, allow_null=True)
    item_variant = serializers.PrimaryKeyRelatedField(
        queryset=ItemVariant.objects.select_related("parent_item"), required=False, allow_null=True
    )
    quantity = serializers.IntegerField(min_value=1)
    source = serializers.PrimaryKeyRelatedField(queryset=StorageLocation.objects.all(), required=False)

    def validate(self, attrs):
        if (attrs.get("item") is None) == (attrs.get("item_variant") is None):
            raise serializers.ValidationError("Genau ein Artikel oder eine Artikel-Variante ist erforderlich.")
        if attrs.get("source") and attrs["source"].is_member:
            raise serializers.ValidationError({"source": "Ein Mitglieder-Lagerort ist keine Ausleihquelle."})
        return attrs


class BatchLoanSerializer(serializers.Serializer):
    member = serializers.IntegerField(min_value=1)
    items = BatchLoanLineSerializer(many=True, allow_empty=False)
    note = serializers.CharField(required=False, allow_blank=True, default="")
    order_missing = serializers.BooleanField(required=False, default=False)

    def validate_items(self, value):
        identities = [
            ("item", line["item"].pk) if line.get("item") else ("variant", line["item_variant"].pk) for line in value
        ]
        if len(identities) != len(set(identities)):
            raise serializers.ValidationError("Ein Artikel darf in einer Sammelausgabe nur einmal vorkommen.")
        return value


class BatchReturnLineSerializer(serializers.Serializer):
    item = serializers.PrimaryKeyRelatedField(queryset=Item.objects.all(), required=False, allow_null=True)
    item_variant = serializers.PrimaryKeyRelatedField(
        queryset=ItemVariant.objects.select_related("parent_item"), required=False, allow_null=True
    )
    quantity = serializers.IntegerField(min_value=1)
    # Without a target the article goes back to where it was issued from.
    target = serializers.PrimaryKeyRelatedField(queryset=StorageLocation.objects.all(), required=False, allow_null=True)

    def validate(self, attrs):
        if (attrs.get("item") is None) == (attrs.get("item_variant") is None):
            raise serializers.ValidationError("Genau ein Artikel oder eine Artikel-Variante ist erforderlich.")
        if attrs.get("target") is not None and attrs["target"].is_member:
            raise serializers.ValidationError({"target": "Rücknahme nur in einen Lagerort, nicht an ein Mitglied."})
        return attrs


class BatchReturnSerializer(serializers.Serializer):
    member = serializers.IntegerField(min_value=1)
    items = BatchReturnLineSerializer(many=True, allow_empty=False)
    note = serializers.CharField(required=False, allow_blank=True, default="")

    def validate_items(self, value):
        identities = [
            ("item", line["item"].pk) if line.get("item") else ("variant", line["item_variant"].pk) for line in value
        ]
        if len(identities) != len(set(identities)):
            raise serializers.ValidationError("Ein Artikel darf in einer Rücknahme nur einmal vorkommen.")
        return value
