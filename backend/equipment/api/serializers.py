from datetime import date

from rest_framework import serializers

from contacts.models import Contact
from equipment.models import Article, Asset, AssetInspection, EquipmentGroup, InspectionSchedule, InspectionType
from equipment.services import bucket_for


def contact_ref(contact):
    """Adresse aus dem Adressbuch als Verweis (Name, Ort, Telefon) für Anzeigen am Stück."""
    if contact is None:
        return None
    return {
        "id": contact.pk,
        "name": contact.display_name,
        "city": contact.city,
        "phone": contact.phone_work or contact.mobile_work,
        "email": contact.email_work,
    }


class EquipmentGroupSerializer(serializers.ModelSerializer):
    kind_display = serializers.CharField(source="get_kind_display", read_only=True)
    asset_count = serializers.IntegerField(read_only=True, default=None)

    class Meta:
        model = EquipmentGroup
        fields = ["id", "code", "name", "kind", "kind_display", "sort_order", "asset_count"]


def _member(member):
    if member is None:
        return None
    return {"id": member.pk, "name": member.get_full_name()}


def _vehicle(vehicle):
    if vehicle is None:
        return None
    return {"id": vehicle.pk, "name": vehicle.name, "number": vehicle.number, "plate": vehicle.plate}


class AssetSerializer(serializers.ModelSerializer):
    """Listenansicht: alles, was man zum Finden und Einordnen braucht."""

    group = EquipmentGroupSerializer(read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    member = serializers.SerializerMethodField()
    vehicle = serializers.SerializerMethodField()
    place_label = serializers.CharField(read_only=True)
    next_due = serializers.SerializerMethodField()
    bundle = serializers.SerializerMethodField()

    def get_bundle(self, obj):
        if not obj.bundle_id:
            return None
        return {"id": obj.bundle_id, "name": obj.bundle.name, "count": obj.bundle.members.count()}

    class Meta:
        model = Asset
        fields = [
            "id",
            "group",
            "department",
            "article",
            "bundle",
            "number",
            "name",
            "model",
            "category",
            "manufacturer",
            "serial_number",
            "size",
            "barcode",
            "inventory_number",
            "plate",
            "status",
            "status_display",
            "status_note",
            "condition",
            "location",
            "vehicle",
            "compartment",
            "member",
            "assigned_since",
            "retire_by",
            "retired_at",
            "retired_reason",
            "wash_count",
            "max_washes",
            "notes",
            "place_label",
            "next_due",
        ]
        read_only_fields = fields

    def get_member(self, obj):
        return _member(obj.member)

    def get_vehicle(self, obj):
        return _vehicle(obj.vehicle)

    def get_next_due(self, obj):
        schedules = getattr(obj, "prefetched_schedules", None)
        if schedules is None:
            schedules = list(obj.schedules.all())
        if not schedules:
            return None
        first = min(schedules, key=lambda s: s.due_date)
        today = self.context.get("today") or date.today()
        return {"date": first.due_date, "title": first.title, "bucket": bucket_for(first.due_date, today)}


class InspectionSerializer(serializers.ModelSerializer):
    result_display = serializers.CharField(source="get_result_display", read_only=True)
    kind_display = serializers.CharField(source="get_kind_display", read_only=True)
    report = serializers.SerializerMethodField()
    place_contact = serializers.SerializerMethodField()

    def get_report(self, obj):
        return {"id": obj.report_id, "name": obj.report.name} if obj.report_id else None

    def get_place_contact(self, obj):
        return contact_ref(obj.place_contact)

    class Meta:
        model = AssetInspection
        fields = [
            "id",
            "kind",
            "kind_display",
            "code",
            "title",
            "date",
            "result",
            "result_display",
            "valid_until",
            "performed_by",
            "place",
            "place_contact",
            "notes",
            "measurements",
            "report",
        ]


class InspectionTypeSerializer(serializers.ModelSerializer):
    interval = serializers.CharField(source="interval_label", read_only=True)

    class Meta:
        model = InspectionType
        fields = ["id", "code", "name", "kind", "interval", "checklist"]


class InspectRequestSerializer(serializers.Serializer):
    type = serializers.PrimaryKeyRelatedField(queryset=InspectionType.objects.all())
    date = serializers.DateField()
    result = serializers.ChoiceField(choices=["passed", "failed"])
    place = serializers.CharField(required=False, allow_blank=True, default="")
    place_contact = serializers.PrimaryKeyRelatedField(
        queryset=Contact.objects.all(), required=False, allow_null=True, default=None
    )
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    values = serializers.DictField(required=False, default=dict)
    mark_defect = serializers.BooleanField(required=False, default=False)


class BulkInspectRequestSerializer(serializers.Serializer):
    assets = serializers.ListField(child=serializers.IntegerField(), min_length=1, max_length=500)
    code = serializers.CharField()
    date = serializers.DateField()
    result = serializers.ChoiceField(choices=["passed", "failed"])
    place = serializers.CharField(required=False, allow_blank=True, default="")
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class ScheduleSerializer(serializers.ModelSerializer):
    bucket = serializers.SerializerMethodField()
    interval = serializers.SerializerMethodField()

    class Meta:
        model = InspectionSchedule
        fields = ["id", "code", "title", "due_date", "bucket", "last_date", "last_result", "interval"]

    def get_bucket(self, obj):
        return bucket_for(obj.due_date, self.context.get("today") or date.today())

    def get_interval(self, obj):
        return obj.type.interval_label if obj.type else ""


class AssetDetailSerializer(AssetSerializer):
    schedules = serializers.SerializerMethodField()
    inspections = serializers.SerializerMethodField()
    loaded_count = serializers.SerializerMethodField()
    may = serializers.SerializerMethodField()

    class Meta(AssetSerializer.Meta):
        fields = [
            *AssetSerializer.Meta.fields,
            "built_year",
            "purchase_date",
            "in_service_since",
            "barcode2",
            "details",
            "has_fuel_pin",
            "vehicle_fields",
            "manufacturer_contact",
            "supplier_contact",
            "schedules",
            "inspections",
            "allocation_log",
            "loaded_count",
            "may",
            "updated_at",
        ]
        read_only_fields = fields

    has_fuel_pin = serializers.SerializerMethodField()
    allocation_log = serializers.SerializerMethodField()
    manufacturer_contact = serializers.SerializerMethodField()
    supplier_contact = serializers.SerializerMethodField()

    def get_manufacturer_contact(self, obj):
        return contact_ref(obj.manufacturer_contact)

    def get_supplier_contact(self, obj):
        return contact_ref(obj.supplier_contact)

    def get_allocation_log(self, obj):
        """Zuteilungsprotokoll aus MPF (``<G>_PROTO``), neueste zuerst."""
        return [
            {
                "id": e.pk,
                "date": e.date,
                "kind": e.kind,
                "category": e.category,
                "text": e.text,
                "info": e.info,
                "hdz": e.hdz,
            }
            for e in obj.log_entries.all()[:200]
        ]

    vehicle_fields = serializers.SerializerMethodField()

    def get_has_fuel_pin(self, obj):
        return bool(obj.fuel_pin)

    def get_vehicle_fields(self, obj):
        from equipment.vehicle_fields import field_spec, fields_for

        fields = fields_for(obj)
        return field_spec(fields) if fields else []

    def get_schedules(self, obj):
        return ScheduleSerializer(
            obj.schedules.select_related("type").order_by("due_date"), many=True, context=self.context
        ).data

    def get_inspections(self, obj):
        if not self.context.get("show_inspections", True):
            return []
        from django.contrib.contenttypes.models import ContentType
        from django.db.models import Count

        from members.models import Attachment

        rows = InspectionSerializer(
            obj.inspections.select_related("report", "place_contact").order_by("-date", "-pk")[:200], many=True
        ).data
        counts = dict(
            Attachment.objects.filter(
                content_type=ContentType.objects.get_for_model(AssetInspection), object_id__in=[r["id"] for r in rows]
            )
            .values_list("object_id")
            .annotate(n=Count("pk"))
            .order_by()
        )
        for row in rows:
            row["attachment_count"] = counts.get(row["id"], 0)
        return rows

    def get_may(self, obj):
        """Was die angemeldete Person an diesem Stück darf (Abteilung und Gerätegruppe) - steuert die Knöpfe."""
        from equipment.api import permissions as rights

        request = self.context.get("request")
        user = getattr(request, "user", None)
        if user is None:
            return {"change": False, "inspect": False}
        return {"change": rights.may_change(user, obj), "inspect": rights.may_inspect(user, obj)}

    def get_loaded_count(self, obj):
        return obj.loaded_assets.exclude(status=Asset.Status.RETIRED).count() if obj.is_vehicle else 0


EDITABLE_FIELDS = [
    "number",
    "name",
    "model",
    "category",
    "manufacturer",
    "serial_number",
    "size",
    "barcode",
    "barcode2",
    "inventory_number",
    "plate",
    "status",
    "location",
    "compartment",
    "built_year",
    "purchase_date",
    "in_service_since",
    "retire_by",
    "max_washes",
    "notes",
]


def _apply_article(attrs, group_id):
    """Ein Stück mit Artikel übernimmt dessen gemeinsame Felder (sie stehen auch in MPF am Stück)."""
    article = attrs.get("article")
    if article is None:
        return attrs
    if group_id is not None and article.group_id != group_id:
        raise serializers.ValidationError({"article": "Der Artikel gehört zu einer anderen Gerätegruppe."})
    for field in Article.SHARED_FIELDS:
        value = getattr(article, field)
        if value not in (None, ""):
            attrs[field] = value
    return attrs


class AssetUpdateSerializer(serializers.ModelSerializer):
    """Stammdaten pflegen (Phase H); Aussonderung läuft über ``retire``, Ausgabe an Personen über ``assign``/``release``.
    Verladen auf ein Fahrzeug (``vehicle`` + ``compartment``) beendet eine Ausgabe an eine Person."""

    vehicle = serializers.PrimaryKeyRelatedField(
        queryset=Asset.objects.filter(group__kind=EquipmentGroup.Kind.VEHICLE), required=False, allow_null=True
    )
    details = serializers.JSONField(required=False)
    fuel_pin = serializers.CharField(required=False, allow_blank=True, max_length=10, write_only=True)
    article = serializers.PrimaryKeyRelatedField(queryset=Article.objects.all(), required=False, allow_null=True)
    manufacturer_contact = serializers.PrimaryKeyRelatedField(
        queryset=Contact.objects.all(), required=False, allow_null=True
    )
    supplier_contact = serializers.PrimaryKeyRelatedField(
        queryset=Contact.objects.all(), required=False, allow_null=True
    )

    class Meta:
        model = Asset
        fields = [
            *EDITABLE_FIELDS,
            "vehicle",
            "details",
            "fuel_pin",
            "article",
            "manufacturer_contact",
            "supplier_contact",
        ]

    def validate(self, attrs):
        return _apply_article(attrs, self.instance.group_id if self.instance else None)

    def validate_details(self, value):
        from equipment.vehicle_fields import clean_details, fields_for

        fields = fields_for(self.instance) if self.instance is not None else None
        if self.instance is not None and not fields:
            raise serializers.ValidationError("Weitere Daten gibt es nur bei Fahrzeugen und Medizinprodukten.")
        return clean_details(value, fields)

    def validate_fuel_pin(self, value):
        if self.instance is not None and not self.instance.is_vehicle:
            raise serializers.ValidationError("Eine Tank-PIN gibt es nur bei Fahrzeugen.")
        return value.strip()

    def validate_status(self, value):
        if value == Asset.Status.RETIRED:
            raise serializers.ValidationError("Zum Aussondern bitte „Aussondern“ verwenden.")
        return value

    def validate_vehicle(self, value):
        if value is not None and self.instance is not None and value.pk == self.instance.pk:
            raise serializers.ValidationError("Ein Fahrzeug kann nicht auf sich selbst verladen werden.")
        return value

    def update(self, instance, validated_data):
        if "vehicle" in validated_data and validated_data["vehicle"] != instance.vehicle:
            if validated_data["vehicle"] is not None:
                validated_data.setdefault("assigned_since", date.today())
                instance.member = None
            else:
                validated_data["compartment"] = ""
                validated_data["assigned_since"] = None
        maker = validated_data.get("manufacturer_contact")
        if maker is not None and maker != instance.manufacturer_contact and "manufacturer" not in validated_data:
            validated_data["manufacturer"] = maker.display_name[:100]  # Herstellertext wie in MPF mitführen
        return super().update(instance, validated_data)


class AssetCreateSerializer(serializers.ModelSerializer):
    """Neues Stück; mit ``copy_from`` werden die übrigen Angaben vom Vorlagestück übernommen."""

    group = serializers.SlugRelatedField(slug_field="code", queryset=EquipmentGroup.objects.all(), required=False)
    copy_from = serializers.PrimaryKeyRelatedField(queryset=Asset.objects.all(), required=False, allow_null=True)
    vehicle = serializers.PrimaryKeyRelatedField(
        queryset=Asset.objects.filter(group__kind=EquipmentGroup.Kind.VEHICLE), required=False, allow_null=True
    )
    article = serializers.PrimaryKeyRelatedField(queryset=Article.objects.all(), required=False, allow_null=True)

    class Meta:
        model = Asset
        fields = ["group", "department", "copy_from", "vehicle", "article", *EDITABLE_FIELDS]
        extra_kwargs = {"name": {"required": False}, "status": {"required": False}}

    def validate(self, attrs):
        if attrs.get("article") is not None and not attrs.get("group") and attrs.get("copy_from") is None:
            attrs["group"] = attrs["article"].group
        group = attrs.get("group") or (attrs["copy_from"].group if attrs.get("copy_from") else None)
        attrs = _apply_article(attrs, group.pk if group else None)
        template = attrs.get("copy_from")
        if template is None and not attrs.get("group"):
            raise serializers.ValidationError({"group": "Gerätegruppe fehlt."})
        if template is None and not attrs.get("name"):
            raise serializers.ValidationError({"name": "Bezeichnung fehlt."})
        if attrs.get("status") == Asset.Status.RETIRED:
            raise serializers.ValidationError({"status": "Ein neues Stück kann nicht ausgesondert sein."})
        return attrs


class RepairSerializer(serializers.Serializer):
    """Reparatur (MPF ``<G>_REPA``): Bezeichnung höchstens 40, Ort/Firma höchstens 60 Zeichen."""

    title = serializers.CharField(max_length=40)
    date = serializers.DateField()
    place = serializers.CharField(required=False, allow_blank=True, max_length=60, default="")
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    done = serializers.BooleanField(required=False, default=True)


class RetireSerializer(serializers.Serializer):
    date = serializers.DateField(required=False)
    reason = serializers.CharField(required=False, allow_blank=True, max_length=30)


class BulkActionSerializer(serializers.Serializer):
    assets = serializers.ListField(child=serializers.IntegerField(), min_length=1, max_length=500)
    action = serializers.ChoiceField(choices=["load", "status", "retire"])
    vehicle = serializers.PrimaryKeyRelatedField(
        queryset=Asset.objects.filter(group__kind=EquipmentGroup.Kind.VEHICLE), required=False, allow_null=True
    )
    compartment = serializers.CharField(required=False, allow_blank=True, max_length=30, default="")
    status = serializers.ChoiceField(
        choices=[Asset.Status.READY, Asset.Status.DEFECT, Asset.Status.WORKSHOP], required=False
    )
    date = serializers.DateField(required=False)
    reason = serializers.CharField(required=False, allow_blank=True, max_length=30, default="")

    def validate(self, attrs):
        if attrs["action"] == "status" and not attrs.get("status"):
            raise serializers.ValidationError({"status": "Status fehlt."})
        if attrs["action"] == "load" and "vehicle" not in attrs:
            raise serializers.ValidationError({"vehicle": "Fahrzeug fehlt (oder null zum Abladen)."})
        return attrs


class LoadCheckSerializer(serializers.Serializer):
    missing = serializers.ListField(child=serializers.IntegerField(), required=False, default=list)
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class AssignSerializer(serializers.Serializer):
    member = serializers.IntegerField()
    date = serializers.DateField(required=False)


class DueRowSerializer(serializers.ModelSerializer):
    """Eine Zeile der Fälligkeitsliste: Fälligkeit + das Stück, kompakt."""

    bucket = serializers.SerializerMethodField()
    asset = serializers.SerializerMethodField()

    class Meta:
        model = InspectionSchedule
        fields = ["id", "code", "title", "due_date", "bucket", "last_date", "last_result", "asset"]

    def get_bucket(self, obj):
        return bucket_for(obj.due_date, self.context["today"])

    def get_asset(self, obj):
        asset = obj.asset
        return {
            "id": asset.pk,
            "name": asset.name,
            "number": asset.number,
            "size": asset.size,
            "barcode": asset.barcode,
            "group": {"code": asset.group.code, "name": asset.group.name},
            "status": asset.status,
            "status_display": asset.get_status_display(),
            "member": _member(asset.member),
            "vehicle": _vehicle(asset.vehicle),
            "compartment": asset.compartment,
            "location": asset.location,
            "place_label": asset.place_label,
        }
