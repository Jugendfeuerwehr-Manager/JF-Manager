"""Prüfeinträge öffnen und Dokumente an Prüfungen und Stücken (wie in MPF: ``<G>_DOKU`` an ``<G>_PRUEF``/``_STAMM``).

Rechte wie am Stück: Ansehen mit dem Recht, Prüfungen zu sehen; hochladen/entfernen an Prüfungen mit dem Recht zu
prüfen, am Stück mit dem Recht zu ändern - jeweils in Abteilung und Gerätegruppe des Stücks.
"""

from django.contrib.contenttypes.models import ContentType
from django.shortcuts import get_object_or_404
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from equipment.api import permissions as rights
from equipment.api.serializers import InspectionSerializer
from equipment.models import Asset, AssetInspection
from members.models import Attachment


def attachment_rows(owner):
    from django.db.models import Max

    content_type = ContentType.objects.get_for_model(type(owner))
    attachments = (
        Attachment.objects.filter(content_type=content_type, object_id=owner.pk)
        .annotate(last_version=Max("versions__number"))
        .order_by("-uploaded_at")
    )
    return [
        {
            "id": a.pk,
            "name": a.name,
            "description": a.description,
            "size": a.file_size,
            "mime": a.mime_type,
            "uploaded_at": a.uploaded_at,
            "from_mpf": bool(a.external_ref),
            "version": (a.last_version or 0) + 1,  # aktuelle Fassung; frühere stehen in der Vorschau
        }
        for a in attachments
    ]


def upload(request, owner):
    files = request.FILES.getlist("file")
    if not files:
        raise ValidationError({"file": "Bitte eine Datei auswählen."})
    created = []
    for file in files[:10]:
        attachment = Attachment(
            content_object=owner,
            name=(request.data.get("name") or file.name)[:255],
            description=request.data.get("description", "") or "",
            uploaded_by=request.user,
            file=file,
        )
        attachment.save()  # prüft Format, Größe und Kapazität (upload_safety)
        created.append(attachment.pk)
    return Response({"created": created, "attachments": attachment_rows(owner)}, status=201)


def remove(owner, attachment_id):
    content_type = ContentType.objects.get_for_model(type(owner))
    attachment = get_object_or_404(Attachment, pk=attachment_id, content_type=content_type, object_id=owner.pk)
    attachment.file.delete(save=False)
    attachment.delete()
    return Response({"attachments": attachment_rows(owner)})


def download(owner, attachment_id):
    from jf_manager_backend.private_media import private_file_response

    content_type = ContentType.objects.get_for_model(type(owner))
    attachment = get_object_or_404(Attachment, pk=attachment_id, content_type=content_type, object_id=owner.pk)
    return private_file_response(attachment.file, filename=attachment.name)


class InspectionViewSet(mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """``/equipment/inspections/{id}/``: ein Prüfeintrag mit Messwerten, Bericht und Dokumenten."""

    permission_classes = [IsAuthenticated]
    serializer_class = InspectionSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_queryset(self):
        if not rights.may_view(self.request.user, rights.VIEW_INSPECTIONS):
            return AssetInspection.objects.none()
        return rights.filter_visible(
            AssetInspection.objects.select_related("asset__group", "report", "type"),
            self.request.user,
            rights.VIEW_INSPECTIONS,
            prefix="asset__",
        )

    def retrieve(self, request, *args, **kwargs):
        inspection = self.get_object()
        data = InspectionSerializer(inspection).data
        data["asset"] = {"id": inspection.asset_id, "name": str(inspection.asset), "group": inspection.asset.group.code}
        data["attachments"] = attachment_rows(inspection)
        data["may_attach"] = rights.may_inspect(request.user, inspection.asset)
        return Response(data)

    @action(detail=True, methods=["get", "post"])
    def attachments(self, request, pk=None):
        inspection = self.get_object()
        if request.method == "GET":
            return Response(attachment_rows(inspection))
        if not rights.may_inspect(request.user, inspection.asset):
            raise PermissionDenied("Keine Berechtigung, an dieser Prüfung Dokumente abzulegen.")
        return upload(request, inspection)

    @action(detail=True, methods=["get", "delete"], url_path=r"attachments/(?P<attachment_id>\d+)")
    def attachment(self, request, pk=None, attachment_id=None):
        inspection = self.get_object()
        if request.method == "GET":
            return download(inspection, attachment_id)
        if not rights.may_inspect(request.user, inspection.asset):
            raise PermissionDenied("Keine Berechtigung.")
        return remove(inspection, attachment_id)


def attachment_scope(user, safe=True):
    """Für die allgemeine Anhang-API (Versionen, ersetzen): Q auf die Anhänge an sichtbaren Stücken und Prüfungen.
    Schreiben wird je Anhang über :func:`may_write_owner` geprüft."""
    from django.db.models import Q

    from equipment.models import Article

    allowed = Q(pk__in=[])
    if rights.may_view(user, rights.VIEW):
        assets = rights.filter_visible(Asset.objects.all(), user, rights.VIEW)
        allowed |= Q(content_type=ContentType.objects.get_for_model(Asset), object_id__in=assets.values("pk"))
        allowed |= Q(content_type=ContentType.objects.get_for_model(Article))  # Artikel: wer Geräte sieht
    if rights.may_view(user, rights.VIEW_INSPECTIONS):
        inspections = rights.filter_visible(
            AssetInspection.objects.all(), user, rights.VIEW_INSPECTIONS, prefix="asset__"
        )
        allowed |= Q(
            content_type=ContentType.objects.get_for_model(AssetInspection), object_id__in=inspections.values("pk")
        )
    return allowed


def may_write_owner(user, owner):
    """``None``: kein Geräte-Besitzer. Sonst dieselben Rechte wie beim Hochladen/Entfernen."""
    if isinstance(owner, Asset):
        return rights.may_change(user, owner)
    if isinstance(owner, AssetInspection):
        return rights.may_inspect(user, owner.asset)
    from equipment.models import Article

    if isinstance(owner, Article):
        from equipment.api.rooms import may_manage

        return may_manage(user)
    return None


def asset_attachments(view, request, asset: Asset):
    if request.method == "GET":
        return Response(attachment_rows(asset))
    if not rights.may_change(request.user, asset):
        raise PermissionDenied("Keine Berechtigung, an diesem Stück Dokumente abzulegen.")
    return upload(request, asset)
