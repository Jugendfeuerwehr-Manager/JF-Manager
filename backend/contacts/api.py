"""Adressbuch: Adressen/Lieferanten mit Ansprechpersonen pflegen, Orte als PLZ-Vorschläge.

Lesen mit ``contacts.view_contact``, Pflegen mit ``add/change/delete_contact``. Orte darf jede angemeldete Person
lesen (Vorschlag in Adressformularen), pflegen nur mit ``contacts.change_place``.
"""

from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import SAFE_METHODS, IsAuthenticated
from rest_framework.response import Response

from contacts.models import Contact, ContactPerson, Place

VIEW, ADD, CHANGE, DELETE = (f"contacts.{a}_contact" for a in ("view", "add", "change", "delete"))
SUPPLIER_FIELDS = (
    "customer_number",
    "creditor_number",
    "vat_id",
    "payment_terms",
    "delivery_terms",
    "discount",
    "online_shop",
    "account_holder",
    "iban",
    "bic",
    "bank",
)


def _clean_list(value):
    if not isinstance(value, list):
        raise ValidationError("Bitte eine Liste angeben.")
    seen, result = set(), []
    for item in value:
        text = str(item or "").strip()[:60]
        if text and text.lower() not in seen:
            seen.add(text.lower())
            result.append(text)
    return result


class PersonSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)

    class Meta:
        model = ContactPerson
        fields = ["id", "salutation", "first_name", "last_name", "function", "phone", "mobile", "email", "notes"]


class ContactSerializer(serializers.ModelSerializer):
    people = PersonSerializer(many=True, required=False)
    display_name = serializers.CharField(read_only=True)
    in_use = serializers.SerializerMethodField()

    class Meta:
        model = Contact
        fields = [
            "id",
            "is_supplier",
            "display_name",
            "company",
            "short_name",
            "number",
            "extra1",
            "extra2",
            "salutation",
            "first_name",
            "last_name",
            "function",
            "street",
            "postal_code",
            "city",
            "district",
            "country",
            "phone_work",
            "phone_private",
            "mobile_work",
            "mobile_private",
            "fax_work",
            "fax_private",
            "email_work",
            "email_private",
            "website",
            "reference",
            "categories",
            "usage",
            "notes",
            *SUPPLIER_FIELDS,
            "archived_at",
            "people",
            "in_use",
            "updated_at",
        ]
        read_only_fields = ["usage", "updated_at"]

    def get_in_use(self, obj):
        counts = getattr(obj, "_in_use", None)
        if counts is None:
            counts = {
                "manufacturer": obj.manufactured_assets.count(),
                "supplier": obj.supplied_assets.count(),
                "inspections": obj.inspections.count(),
            }
        return counts

    def validate_categories(self, value):
        return _clean_list(value)

    def validate_discount(self, value):
        if value is not None and value > 100:
            raise ValidationError("Höchstens 100 %.")
        return value

    def validate(self, attrs):
        merged = {
            **({f: getattr(self.instance, f) for f in ("company", "first_name", "last_name")} if self.instance else {}),
            **attrs,
        }
        if not any(str(merged.get(f) or "").strip() for f in ("company", "first_name", "last_name")):
            raise ValidationError({"company": "Bitte eine Firma oder einen Namen angeben."})
        for field in ("email_work", "email_private"):
            value = str(attrs.get(field) or "").strip()
            if value and "@" not in value:
                raise ValidationError({field: "Bitte eine gültige E-Mail-Adresse angeben."})
        if attrs.get("iban"):
            attrs["iban"] = attrs["iban"].replace(" ", "").upper()
        return attrs

    def _save_people(self, contact, people):
        if people is None:
            return
        keep = []
        for position, data in enumerate(people):
            person_id = data.pop("id", None)
            person = contact.people.filter(pk=person_id).first() if person_id else None
            person = person or ContactPerson(contact=contact)
            for key, value in data.items():
                setattr(person, key, value)
            person.sort_order = position
            person.save()
            keep.append(person.pk)
        contact.people.exclude(pk__in=keep).delete()

    def create(self, validated_data):
        people = validated_data.pop("people", None)
        with transaction.atomic():
            contact = Contact.objects.create(**validated_data)
            self._save_people(contact, people)
        return contact

    def update(self, instance, validated_data):
        people = validated_data.pop("people", None)
        with transaction.atomic():
            for key, value in validated_data.items():
                setattr(instance, key, value)
            instance.save()
            self._save_people(instance, people)
        return instance


class ContactListSerializer(serializers.ModelSerializer):
    display_name = serializers.CharField(read_only=True)
    person_name = serializers.CharField(read_only=True)

    class Meta:
        model = Contact
        fields = [
            "id",
            "is_supplier",
            "display_name",
            "person_name",
            "short_name",
            "street",
            "postal_code",
            "city",
            "phone_work",
            "mobile_work",
            "email_work",
            "categories",
            "usage",
            "archived_at",
        ]


class ContactViewSet(viewsets.ModelViewSet):
    """``/contacts/``: Suche ``?q=``, ``?kind=supplier|address``, ``?category=``, ``?archived=1``."""

    permission_classes = [IsAuthenticated]
    pagination_class = None

    def _require(self, perm):
        user = self.request.user
        if not (user.is_superuser or user.has_perm(perm)):
            raise PermissionDenied("Keine Berechtigung für das Adressbuch.")

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if request.method in SAFE_METHODS:
            self._require(VIEW)
        else:
            write = CHANGE if self.action == "archive" else {"POST": ADD, "DELETE": DELETE}.get(request.method, CHANGE)
            self._require(write)

    def get_serializer_class(self):
        return ContactListSerializer if self.action == "list" else ContactSerializer

    def get_queryset(self):
        qs = Contact.objects.all()
        params = self.request.query_params
        if self.action == "list":
            qs = qs.filter(archived_at__isnull=params.get("archived") != "1")
            kind = params.get("kind")
            if kind == "supplier":
                qs = qs.filter(is_supplier=True)
            elif kind == "address":
                qs = qs.filter(is_supplier=False)
            if params.get("q"):
                for word in params["q"].split()[:5]:
                    qs = qs.filter(
                        Q(company__icontains=word)
                        | Q(short_name__icontains=word)
                        | Q(first_name__icontains=word)
                        | Q(last_name__icontains=word)
                        | Q(city__icontains=word)
                        | Q(postal_code__startswith=word)
                        | Q(categories__icontains=word)
                        | Q(usage__icontains=word)
                        | Q(people__last_name__icontains=word)
                    )
                qs = qs.distinct()
            if params.get("category"):
                qs = qs.filter(categories__icontains=params["category"])
        else:
            qs = qs.prefetch_related("people")
        return qs

    def perform_destroy(self, instance):
        in_use = (
            instance.manufactured_assets.exists() or instance.supplied_assets.exists() or instance.inspections.exists()
        )
        if in_use:  # verknüpfte Adressen nicht löschen, nur archivieren
            raise ValidationError(
                "Die Adresse ist mit Geräten oder Prüfungen verknüpft. Bitte archivieren statt löschen."
            )
        instance.delete()

    @action(detail=True, methods=["post"])
    def archive(self, request, pk=None):
        contact = self.get_object()
        contact.archived_at = None if request.data.get("restore") else timezone.localdate()
        contact.save(update_fields=["archived_at", "updated_at"])
        return Response(ContactSerializer(contact).data)

    @action(detail=False, methods=["get"])
    def categories(self, request):
        """Alle verwendeten Adressarten mit Anzahl (für Filter und Vorschläge)."""
        counts = {}
        for values in Contact.objects.filter(archived_at__isnull=True).values_list("categories", flat=True):
            for value in values or []:
                counts[value] = counts.get(value, 0) + 1
        return Response(sorted(({"name": k, "count": v} for k, v in counts.items()), key=lambda r: r["name"].lower()))

    @action(detail=True, methods=["get"])
    def links(self, request, pk=None):
        """Wo die Adresse verwendet wird: Stücke (Hersteller/Lieferant) und Prüfungen (Prüfstelle)."""
        contact = self.get_object()
        assets = (
            contact.manufactured_assets.select_related("group")
            .order_by("group__sort_order", "name")
            .values("id", "name", "number", "group__name")[:100]
        )
        supplied = contact.supplied_assets.order_by("name").values("id", "name", "number")[:100]
        inspections = (
            contact.inspections.values("type__name", "title", "code").annotate(n=Count("pk")).order_by("-n")[:20]
        )
        return Response(
            {
                "manufactured": list(assets),
                "supplied": list(supplied),
                "inspections": [
                    {"name": row["type__name"] or row["title"] or row["code"], "count": row["n"]} for row in inspections
                ],
            }
        )


class PlaceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Place
        fields = ["id", "postal_code", "city", "district", "dialing_code"]

    def validate_city(self, value):
        value = value.strip()
        if not value:
            raise ValidationError("Bitte einen Ort angeben.")
        return value


class PlaceViewSet(viewsets.ModelViewSet):
    """``/contacts/places/?q=694``: Orte (PLZ, Ort, Ortsteil, Vorwahl)."""

    permission_classes = [IsAuthenticated]
    serializer_class = PlaceSerializer
    pagination_class = None

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        user = request.user
        if request.method not in SAFE_METHODS and not (user.is_superuser or user.has_perm("contacts.change_place")):
            raise PermissionDenied("Keine Berechtigung, Orte zu pflegen.")

    def get_queryset(self):
        qs = Place.objects.all()
        query = (self.request.query_params.get("q") or "").strip()
        if query:
            qs = qs.filter(Q(postal_code__startswith=query) | Q(city__istartswith=query))
        return qs[:200] if self.action == "list" else qs
