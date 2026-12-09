"""``/equipment/articles/``: Artikel pflegen, aus dem Bestand vorschlagen und Stücke zuordnen."""

from django.db import transaction
from django.db.models import Count, Q
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from equipment import articles
from equipment.api import permissions as rights
from equipment.api.rooms import may_manage
from equipment.models import Article, Asset, EquipmentGroup
from equipment.services import recompute


class ArticleSerializer(serializers.ModelSerializer):
    group = serializers.SlugRelatedField(slug_field="code", queryset=EquipmentGroup.objects.all())
    group_name = serializers.CharField(source="group.name", read_only=True)
    count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Article
        fields = [
            "id",
            "group",
            "group_name",
            "name",
            "model",
            "manufacturer",
            "category",
            "description",
            "max_washes",
            "retire_after_years",
            "count",
        ]

    def validate_name(self, value):
        value = " ".join(value.split())
        if not value:
            raise serializers.ValidationError("Bitte eine Bezeichnung eingeben.")
        return value

    def validate(self, attrs):
        moved = self.instance is not None and "group" in attrs and attrs["group"] != self.instance.group
        if moved and self.instance.assets.exists():
            raise serializers.ValidationError({"group": "Die Gerätegruppe eines Artikels mit Stücken bleibt fest."})
        return attrs


class AssignSerializer(serializers.Serializer):
    assets = serializers.ListField(child=serializers.IntegerField(), min_length=1, max_length=500)


class ArticleViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = ArticleSerializer
    pagination_class = None

    def get_queryset(self):
        visible = rights.filter_visible(Asset.objects.exclude(status=Asset.Status.RETIRED), self.request.user)
        qs = Article.objects.select_related("group").annotate(
            count=Count("assets", filter=Q(assets__in=visible), distinct=True)
        )
        if self.request.query_params.get("group"):
            qs = qs.filter(group__code=self.request.query_params["group"])
        return qs

    def check_permissions(self, request):
        super().check_permissions(request)
        if not rights.may_view(request.user):
            raise PermissionDenied("Keine Berechtigung für Geräte & PSA.")
        if self.action not in {"list", "retrieve", "suggestions"} and not may_manage(request.user):
            raise PermissionDenied("Keine Berechtigung, Artikel zu pflegen.")

    def perform_update(self, serializer):
        with transaction.atomic():
            article = serializer.save()
            changed = articles.propagate(article)
        self._changed = changed

    def update(self, request, *args, **kwargs):
        response = super().update(request, *args, **kwargs)
        response.data["updated_assets"] = getattr(self, "_changed", 0)
        return response

    def destroy(self, request, *args, **kwargs):
        article = self.get_object()
        article.assets.update(article=None)  # Stücke bleiben mit ihren Daten erhalten
        article.delete()
        return Response(status=204)

    @action(detail=False, methods=["get"])
    def suggestions(self, request):
        qs = rights.filter_visible(Asset.objects.exclude(group__kind=EquipmentGroup.Kind.VEHICLE), request.user)
        items = articles.suggestions(qs)
        return Response({"items": items, "may_manage": may_manage(request.user)})

    @action(detail=False, methods=["post"])
    def adopt(self, request):
        keys = request.data.get("keys")
        if keys is not None and not isinstance(keys, list):
            raise serializers.ValidationError({"keys": "Liste erwartet."})
        qs = rights.filter_visible(Asset.objects.exclude(group__kind=EquipmentGroup.Kind.VEHICLE), request.user)
        return Response(articles.adopt(qs, set(keys) if keys is not None else None))

    @action(detail=True, methods=["post"])
    def assign(self, request, pk=None):
        """Stücke diesem Artikel zuordnen; ihre gemeinsamen Felder werden aus dem Artikel übernommen."""
        article = self.get_object()
        data = AssignSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        ids = data.validated_data["assets"]
        found = {a.pk: a for a in rights.filter_visible(Asset.objects.all(), request.user).filter(pk__in=ids)}
        results, ok = [], []
        for asset_id in ids:
            asset = found.get(asset_id)
            if asset is None or not rights.may_change(request.user, asset):
                results.append(
                    {"asset": asset_id, "status": "error", "error": "Keine Berechtigung oder nicht gefunden."}
                )
            elif asset.group_id != article.group_id:
                results.append({"asset": asset_id, "status": "error", "error": "Andere Gerätegruppe."})
            else:
                ok.append(asset)
                results.append({"asset": asset_id, "status": "done"})
        articles.assign(article, ok)
        recompute([a.pk for a in ok])
        return Response({"results": results, "done": len(ok)})
