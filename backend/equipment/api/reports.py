"""Prüfbericht (PDF) übernehmen: hochladen → Stücke erkennen → je Stück Prüfart und Ergebnis → Prüfungen erfassen.

Ablauf im Dialog:

1. ``POST /equipment/reports/`` (Datei, optional ``group``) liest den Text und liefert erkannte Stücke mit Kontextzeile,
   Ergebnis-Vorschlag und den Prüfarten der Gruppe (die fälligste vorausgewählt), dazu nicht zugeordnete Codes.
2. ``POST /equipment/reports/{id}/match/`` ergänzt von Hand eingegebene Codes (z. B. bei gescannten PDFs).
3. ``POST /equipment/reports/{id}/record/`` erfasst die Prüfungen; jede verweist auf den Bericht.
"""

import hashlib
from datetime import date

from django.http import FileResponse
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from equipment import reports
from equipment.api import permissions as rights
from equipment.inspections import InspectionError, record
from equipment.models import Asset, InspectionReport, InspectionType

MAX_BYTES = 10 * 1024 * 1024  # wie upload_safety für Dokumente


def _asset_row(asset, today):
    schedules = {s.code.upper(): s.due_date for s in asset.schedules.all()}
    types = sorted(
        InspectionType.objects.filter(group_id=asset.group_id),
        key=lambda t: (schedules.get(t.code.upper()) or date.max, t.name),
    )
    return {
        "id": asset.pk,
        "name": asset.name,
        "number": asset.number,
        "barcode": asset.barcode,
        "size": asset.size,
        "group": {"code": asset.group.code, "name": asset.group.name},
        "place_label": asset.place_label,
        "status": asset.status,
        "types": [
            {
                "id": t.pk,
                "code": t.code,
                "name": t.name,
                "kind": t.kind,
                "checklist": t.checklist,
                "due_date": schedules.get(t.code.upper()),
                "overdue": bool(schedules.get(t.code.upper()) and schedules[t.code.upper()] < today),
            }
            for t in types
        ],
    }


class ItemSerializer(serializers.Serializer):
    asset = serializers.IntegerField()
    type = serializers.IntegerField()
    result = serializers.ChoiceField(choices=["passed", "failed"])
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    values = serializers.DictField(required=False, default=dict)  # {Prüfpunkt-Position: Messwert}


class RecordSerializer(serializers.Serializer):
    date = serializers.DateField()
    place = serializers.CharField(required=False, allow_blank=True, default="", max_length=100)
    mark_defect = serializers.BooleanField(required=False, default=True)
    items = ItemSerializer(many=True)


class InspectionReportViewSet(viewsets.GenericViewSet):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_queryset(self):
        return InspectionReport.objects.all()

    def _assets(self, group=None):
        qs = batch_assets(self.request.user).prefetch_related("schedules")
        if group:
            qs = qs.filter(group__code=group)
        return qs

    def _result(self, report, text_or_codes, group):
        today = date.today()
        matches, unknown = reports.match(text_or_codes, self._assets(group))
        rows = []
        for m in matches:
            row = _asset_row(m["asset"], today)
            inspections = [t for t in row["types"] if t["kind"] == "inspection"]
            # Bericht eines Dienstleisters: eine „Extern“-Prüfart passt am besten, sonst die fälligste Prüfung
            external = next((t for t in inspections if "extern" in t["name"].lower()), None)
            suggested = external or (inspections[0] if inspections else (row["types"][0] if row["types"] else None))
            cleaning = next((t for t in row["types"] if t["kind"] == "cleaning"), None) if m["mentions_wash"] else None
            rows.append(
                {
                    "code": m["code"],
                    "line": m["line"],
                    "suggest_failed": m["suggest_failed"],
                    "limited": m["limited"],
                    "summary": m["summary"],
                    "holder_mismatch": m["holder_mismatch"],
                    "suggested_type": suggested["id"] if suggested else None,
                    "also_type": cleaning["id"] if cleaning else None,
                    "asset": row,
                }
            )
        earlier = (
            InspectionReport.objects.filter(sha1=report.sha1, inspections__isnull=False)
            .exclude(pk=report.pk)
            .distinct()
            .first()
            if report.sha1
            else None
        )
        return {
            "id": report.pk,
            "name": report.name,
            "has_text": bool(report.text.strip()),
            "report_date": reports.report_date(report.text, today),
            "duplicate_of": {
                "name": earlier.name,
                "uploaded_at": earlier.uploaded_at,
                "count": earlier.inspections.count(),
            }
            if earlier
            else None,
            "matches": rows,
            "unknown": unknown,
        }

    def create(self, request):
        if not rights.may_view(request.user, rights.INSPECT):
            raise PermissionDenied("Keine Berechtigung, Prüfungen zu erfassen.")
        upload = request.FILES.get("file")
        if upload is None:
            raise ValidationError({"file": "Bitte einen Prüfbericht (PDF) auswählen."})
        if not upload.name.lower().endswith(".pdf"):
            raise ValidationError({"file": "Nur PDF-Dateien."})
        if upload.size > MAX_BYTES or upload.size == 0:
            raise ValidationError({"file": "Die Datei ist leer oder größer als 10 MB."})
        from jf_manager_backend.upload_safety import validate_upload

        validate_upload(upload)
        upload.seek(0)
        data = upload.read()
        if not data.startswith(b"%PDF"):
            raise ValidationError({"file": "Das ist keine PDF-Datei."})
        upload.seek(0)
        report = InspectionReport(
            name=upload.name[:255],
            sha1=hashlib.sha1(data).hexdigest(),  # Dedup-Kennung, keine Sicherheitsfunktion
            text=reports.extract_text(data)[:500_000],
            uploaded_by=request.user,
        )
        report.file.save(upload.name, upload, save=False)
        report.save()
        return Response(self._result(report, report.text, request.data.get("group") or None), status=201)

    @action(detail=True, methods=["post"])
    def match(self, request, pk=None):
        report = self.get_object()
        codes = request.data.get("codes") or []
        if isinstance(codes, str):
            codes = [c for c in codes.replace(",", " ").split() if c]
        result = self._result(report, list(codes), request.data.get("group") or None)
        result["unknown"] = [
            {"code": str(c).upper(), "line": ""}
            for c in codes
            if str(c).upper() not in {m["code"] for m in result["matches"]}
        ]
        return Response(result)

    @action(detail=True, methods=["get"])
    def file(self, request, pk=None):
        report = self.get_object()
        if not rights.may_view(request.user, rights.VIEW_INSPECTIONS):
            raise PermissionDenied()
        response = FileResponse(report.file.open("rb"), content_type="application/pdf")
        response["Content-Disposition"] = f'inline; filename="{report.name}"'
        response["X-Content-Type-Options"] = "nosniff"
        return response

    @action(detail=True, methods=["post"], url_path="record")
    def record_items(self, request, pk=None):
        return Response(record_batch(request, self.get_object()))


def batch_assets(user):
    return rights.filter_visible(Asset.objects.exclude(status=Asset.Status.RETIRED), user, rights.INSPECT)


def batch_rows(user, asset_ids):
    """Zeilen für den Erfassungsdialog (Stück + Prüfarten der Gruppe, fälligste zuerst) in der gewünschten Reihenfolge."""
    today = date.today()
    assets = batch_assets(user).filter(pk__in=asset_ids).select_related("group", "member", "vehicle")
    by_id = {asset.pk: asset for asset in assets.prefetch_related("schedules")}
    return [_asset_row(by_id[i], today) for i in asset_ids if i in by_id]


def record_batch(request, report=None):
    """Mehrere Prüfungen auf einmal: je Stück Prüfart und Ergebnis; Ergebnis je Stück (Rechte je Stück)."""
    data = RecordSerializer(data=request.data)
    data.is_valid(raise_exception=True)
    values = data.validated_data
    assets = {a.pk: a for a in batch_assets(request.user).filter(pk__in=[i["asset"] for i in values["items"]])}
    types = InspectionType.objects.in_bulk([i["type"] for i in values["items"]])
    results = []
    for item in values["items"]:
        asset = assets.get(item["asset"])
        inspection_type = types.get(item["type"])
        if asset is None or not rights.may_inspect(request.user, asset):
            results.append(
                {"asset": item["asset"], "status": "error", "error": "Keine Berechtigung oder nicht gefunden."}
            )
            continue
        if inspection_type is None:
            results.append({"asset": item["asset"], "status": "error", "error": "Prüfart fehlt."})
            continue
        try:
            inspection = record(
                asset,
                request.user,
                inspection_type=inspection_type,
                date=values["date"],
                result=item["result"],
                place=values["place"],
                notes=item["notes"] or (f"Prüfbericht {report.name}" if report else ""),
                values=item["values"],
                mark_defect=values["mark_defect"],
                report=report,
            )
        except InspectionError as exc:
            results.append({"asset": item["asset"], "status": "error", "error": str(exc)})
            continue
        results.append({"asset": item["asset"], "status": "recorded", "inspection": inspection.pk})
    return {"results": results, "recorded": sum(1 for r in results if r["status"] == "recorded")}
