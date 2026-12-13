"""WSS-Consumer für den MPF-Connector (Protokoll siehe docs/domains/external-sync-mpf.md).

Connector → Server: hello, status, request (ensure_department | apply | delete | bind | snapshot |
                   qualification_type | qualification | attachment | attachment_content |
                   equipment_types | assets | asset_inspections | member_events), ack, ping
Server → Connector: welcome, response, change, pong, error
"""

import asyncio
import logging

from asgiref.sync import sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.db import IntegrityError, transaction
from django.utils import timezone

from external_sync.models import ConnectorDevice, ConnectorInbox, SyncOutboxEvent
from settings_manager.modules import is_enabled as module_enabled

from . import PROTOCOL_VERSION
from .accounts import apply_accounts, delete_account
from .apply import ApplyError, apply_delete, apply_upsert, bind_existing, ensure_department, snapshot
from .documents import (
    MIRROR_TYPES,
    apply_attachment,
    apply_attachment_version,
    apply_qualification,
    apply_qualification_type,
    attachment_content,
    delete_mirror,
)
from .equipment import EQUIPMENT_TYPES, apply_assets, apply_inspection_types, apply_inspections, delete_equipment
from .history import HISTORY_TYPES, apply_member_events, delete_history

logger = logging.getLogger(__name__)

PUMP_INTERVAL_SECONDS = 1.0
PUMP_BATCH = 100
# Nur lesend: weder Schreibsperre noch Idempotenz-Cache (Dateiinhalte gehören nicht in ConnectorInbox).
READ_ACTIONS = {
    "snapshot",
    "attachment_content",
    "asset_secret",
    "conflicts",
    "leading_modules",
    "leading_applied",
}  # Antworten nie im Eingang speichern
CLOSE_UNAUTHORIZED = 4401
CLOSE_PROTOCOL = 4400
CLOSE_MODULE_OFF = 4404


def _load_device(device_id):
    return ConnectorDevice.objects.select_related("job").filter(pk=device_id).first()


def _touch(device_id, **fields):
    fields["last_seen_at"] = timezone.now()
    ConnectorDevice.objects.filter(pk=device_id).update(**fields)


def _handle_request(device, action, payload):
    job = device.job
    if action == "snapshot":
        return {"items": snapshot(job, payload.get("object_type", ""), payload.get("since"))}
    if action == "attachment_content":
        return attachment_content(job, int(payload["jfm_id"]))
    if action == "conflicts":  # auch bei angehaltenem Schreiben: Konflikte sollen sichtbar bleiben
        from .conflicts import report_conflicts

        return report_conflicts(device, payload.get("items") or [])
    if not device.accepts_writes:
        raise ApplyError("Schema inkompatibel oder pausiert: keine Schreibvorgänge.")
    if action == "ensure_department":
        return ensure_department(
            job,
            source_key=payload["source_key"],
            name=payload.get("name") or payload["source_key"],
            kind=payload.get("kind", "sonstige"),
            target_department_id=payload.get("target_department_id"),
            auto_create=bool(payload.get("auto_create", True)),
            rename_from=payload.get("rename_from") or "",
        )
    if action == "apply":
        return apply_upsert(
            job,
            payload["object_type"],
            payload["external_id"],
            payload.get("fields") or {},
            department_id=payload.get("department_id"),
            allow_create=bool(payload.get("allow_create", True)),
        )
    if action == "qualification_type":
        return apply_qualification_type(job, payload["external_id"], payload.get("fields") or {})
    if action == "qualification":
        return apply_qualification(job, payload["external_id"], payload.get("fields") or {})
    if action == "attachment":
        return apply_attachment(job, payload["external_id"], payload)
    if action == "asset_log":  # Zuteilungsprotokoll <G>_PROTO (nur lesen)
        from .asset_log import apply_asset_log

        return apply_asset_log(job, payload.get("items") or [], payload.get("deleted") or [])
    if action == "attachment_version":  # frühere MPF-Revision eines Dokuments
        return apply_attachment_version(job, payload["external_id"], payload)
    if action == "equipment_types":
        return apply_inspection_types(job, payload.get("items") or [])
    if action == "assets":
        return apply_assets(job, payload.get("items") or [])
    if action == "asset_inspections":
        return apply_inspections(job, payload.get("items") or [])
    if action == "vehicle_log":
        from .vehicle_log import apply_vehicle_log

        return apply_vehicle_log(job, payload.get("items") or [])
    if action == "member_events":
        return apply_member_events(job, payload.get("items") or [])
    if action == "accounts":
        return apply_accounts(job, payload.get("items") or [])
    if action == "asset_secret":
        from .equipment import asset_secret

        return asset_secret(job, int(payload["jfm_id"]))
    if action == "value_lists":
        from .catalogs import apply_value_lists

        return apply_value_lists(job, payload.get("items") or [])
    if action == "contacts":  # Adressbuch: ADR_STAMM/LIF_STAMM (Phase I)
        from .contacts import apply_contacts

        return apply_contacts(job, payload.get("items") or [])
    if action == "leading_modules":  # Ablösung: im JF Manager führende Module (nur lesen)
        from .leading import leading_modules

        return leading_modules(job)
    if action == "leading_applied":
        from .leading import report_applied

        return report_applied(job, payload)
    if action == "award_rule_bound":  # im JFM angelegte Regel ist in MPF angelegt
        from .awards import rule_bound

        return rule_bound(job, payload)
    if action == "award_rules":  # Regeln für Ehrungen/Beförderungen (MPF → JFM, vollständiger Satz)
        from .awards import apply_award_rules

        return apply_award_rules(job, payload.get("items") or [], bool(payload.get("complete", True)))
    if action == "places":  # Orte: PAR_ORT
        from .contacts import apply_places

        return apply_places(job, payload.get("items") or [])
    if action == "delete":
        if payload["object_type"] == "contact":
            from .contacts import delete_contact

            return delete_contact(job, payload["external_id"])
        if payload["object_type"] == "place":
            from .contacts import delete_place

            return delete_place(job, payload["external_id"])
        if payload["object_type"] == "account":
            return delete_account(job, payload["external_id"])
        if payload["object_type"] == "value_list":
            from .catalogs import delete_value

            return delete_value(job, payload["external_id"])
        if payload["object_type"] == "vehicle_log":
            from .vehicle_log import delete_vehicle_log

            return delete_vehicle_log(job, payload["external_id"])
        if payload["object_type"] in HISTORY_TYPES:
            return delete_history(job, payload["external_id"])
        if payload["object_type"] in EQUIPMENT_TYPES:
            return delete_equipment(job, payload["object_type"], payload["external_id"])
        if payload["object_type"] in MIRROR_TYPES:
            return delete_mirror(job, payload["object_type"], payload["external_id"])
        return apply_delete(job, payload["object_type"], payload["external_id"], payload.get("mode", "archive"))
    if action == "bind":
        return bind_existing(job, payload["object_type"], payload["jfm_id"], payload["external_id"])
    raise ApplyError(f"Unbekannte Aktion '{action}'.")


def _process_request(device_id, msg_id, action, payload):
    device = _load_device(device_id)
    if device is None or device.status != ConnectorDevice.Status.ACTIVE:
        return {"ok": False, "error": "Gerät gesperrt."}
    cached = (
        ConnectorInbox.objects.filter(job=device.job, msg_id=msg_id).first() if action not in READ_ACTIONS else None
    )
    if cached:
        return cached.response
    try:
        response = {"ok": True, "data": _handle_request(device, action, payload)}
    except (ApplyError, KeyError, ValueError, TypeError) as exc:
        response = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
    if action not in READ_ACTIONS:
        try:
            with transaction.atomic():
                ConnectorInbox.objects.create(job=device.job, msg_id=msg_id, response=response)
        except IntegrityError:
            pass
    return response


def _pending_events(job_id, after_id):
    events = SyncOutboxEvent.objects.filter(job_id=job_id, acked_at__isnull=True, id__gt=after_id).order_by("id")[
        :PUMP_BATCH
    ]
    return [
        {
            "type": "change",
            "seq": event.pk,
            "object_type": event.object_type,
            "operation": event.operation,
            "jfm_id": event.object_id,
            "external_id": event.external_id,
            "payload": event.payload,
        }
        for event in events
    ]


def _ack(device_id, job_id, seq, result):
    updated = SyncOutboxEvent.objects.filter(job_id=job_id, pk=seq, acked_at__isnull=True).update(
        acked_at=timezone.now(), result=result or {}
    )
    if updated:
        ConnectorDevice.objects.filter(pk=device_id, last_acked_seq__lt=seq).update(last_acked_seq=seq)


def _device_accepts_writes(device_id):
    device = ConnectorDevice.objects.filter(pk=device_id).only("schema_state", "status").first()
    return bool(device and device.status == ConnectorDevice.Status.ACTIVE and device.accepts_writes)


class ConnectorConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        self.device_id = self.scope.get("connector_device_id")
        self.pump_task = None
        if not self.device_id:
            await self.close(code=CLOSE_UNAUTHORIZED)
            return
        if not await sync_to_async(module_enabled)("mpf"):
            await self.close(code=CLOSE_MODULE_OFF)  # Modul „MPF-Anbindung“ in den Einstellungen aus
            return
        device = await sync_to_async(_load_device)(self.device_id)
        self.job_id = device.job_id
        await self.accept()
        from .conflicts import open_session

        self.session_id = await sync_to_async(open_session)(self.device_id)

    async def disconnect(self, code):
        if self.pump_task:
            self.pump_task.cancel()
        if getattr(self, "session_id", None):
            from .conflicts import close_session

            await sync_to_async(close_session)(self.session_id, code)

    async def receive_json(self, content, **kwargs):
        kind = content.get("type")
        if kind == "hello":
            await self._hello(content)
        elif kind == "status":
            await sync_to_async(_touch)(
                self.device_id,
                schema_state=content.get("schema_state", ConnectorDevice.SchemaState.UNKNOWN),
                schema_version=str(content.get("schema_version", ""))[:30],
                schema_details=content.get("details") or [],
            )
        elif kind == "request":
            response = await sync_to_async(_process_request)(
                self.device_id, str(content.get("msg_id", ""))[:64], content.get("action"), content.get("payload") or {}
            )
            await self.send_json({"type": "response", "msg_id": content.get("msg_id"), **response})
        elif kind == "ack":
            await sync_to_async(_ack)(self.device_id, self.job_id, int(content.get("seq", 0)), content.get("result"))
        elif kind == "ping":
            await sync_to_async(_touch)(self.device_id)
            await self.send_json({"type": "pong"})
        else:
            await self.send_json({"type": "error", "error": f"Unbekannter Nachrichtentyp '{kind}'."})

    async def _hello(self, content):
        protocol = content.get("protocol")
        if protocol != PROTOCOL_VERSION:
            await self.send_json({"type": "error", "error": f"Protokollversion {protocol} nicht unterstützt."})
            await self.close(code=CLOSE_PROTOCOL)
            return
        await sync_to_async(_touch)(
            self.device_id,
            protocol_version=protocol,
            connector_version=str(content.get("connector_version", ""))[:50],
        )
        await self.send_json(
            {
                "type": "welcome",
                "protocol": PROTOCOL_VERSION,
                "device_id": self.device_id,
                "job_id": self.job_id,
                "server_time": timezone.now().isoformat(),
            }
        )
        if self.pump_task is None:
            self.pump_task = asyncio.create_task(self._pump())

    async def _pump(self):
        """Liefert unbestätigte Ausgangsereignisse der Reihe nach; pausiert bei inkompatiblem Schema."""
        last_sent = 0
        try:
            while True:
                if not await sync_to_async(_device_accepts_writes)(self.device_id):
                    last_sent = 0  # nach Freigabe alles Unbestätigte erneut senden
                    await asyncio.sleep(PUMP_INTERVAL_SECONDS * 5)
                    continue
                events = await sync_to_async(_pending_events)(self.job_id, last_sent)
                for event in events:
                    await self.send_json(event)
                    last_sent = event["seq"]
                if not events:
                    await asyncio.sleep(PUMP_INTERVAL_SECONDS)
        except asyncio.CancelledError:
            return
        except Exception:
            logger.exception("Outbox-Pumpe für Gerät %s abgebrochen", self.device_id)
            await self.close()
