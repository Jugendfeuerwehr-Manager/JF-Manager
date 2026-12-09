"""Konflikte und Verbindungsprotokoll des MPF-Connectors.

- ``report_conflicts``: Der Connector meldet seine offenen Konflikte (vollständige Liste). Neue werden angelegt, nicht
  mehr gemeldete als erledigt markiert. Die Antwort enthält die im JF Manager getroffenen Entscheidungen, die der
  Connector dann umsetzt (gewählten Wert auf die andere Seite schreiben, als neue Basis übernehmen).
- ``open_session``/``close_session``: Beginn und Ende jeder Verbindung; daraus ergeben sich die Zeiten ohne
  Verbindung (``outages``).
"""

from datetime import timedelta
from itertools import pairwise

from django.utils import timezone
from django.utils.dateparse import parse_datetime

from external_sync.models import ConnectorDevice, ConnectorSession, SyncConflict

CLOSE_REASONS = {
    1000: "normal beendet",
    1001: "Connector/Server neu gestartet",
    1006: "Verbindung abgebrochen (Netz)",
    1011: "Fehler im Server",
    4400: "Protokollfehler",
    4401: "nicht berechtigt (Gerät gesperrt?)",
    4404: "Modul MPF-Anbindung ausgeschaltet",
}


def report_conflicts(device, items):
    now = timezone.now()
    seen = set()
    for item in items:
        local_id = int(item["id"])
        seen.add(local_id)
        detected = parse_datetime(str(item.get("created_at", ""))) or now
        SyncConflict.objects.update_or_create(
            device=device,
            local_id=local_id,
            defaults={
                "job": device.job,
                "entity": str(item.get("entity", ""))[:40],
                "external_id": str(item.get("external_id", ""))[:120],
                "field": str(item.get("field", ""))[:60],
                "base": str(item.get("base", "")),
                "mpf_value": str(item.get("mpf", "")),
                "jfm_value": str(item.get("jfm", "")),
                "detected_at": detected,
                "resolved_at": None,
            },
        )
    SyncConflict.objects.filter(device=device, resolved_at__isnull=True).exclude(local_id__in=seen).update(
        resolved_at=now
    )
    decisions = SyncConflict.objects.filter(device=device, resolved_at__isnull=True).exclude(decision="")
    return {"decisions": [{"id": c.local_id, "take": c.decision} for c in decisions]}


def open_session(device_id):
    now = timezone.now()
    # Nicht sauber beendete Verbindung (Server/Gateway hart beendet, Netz weg ohne Abmeldung): Ende = letzter Kontakt
    # des Connectors (Herzschlag alle 30 s), sonst ginge die Ausfallzeit verloren.
    last_seen = ConnectorDevice.objects.filter(pk=device_id).values_list("last_seen_at", flat=True).first()
    for stale in ConnectorSession.objects.filter(device_id=device_id, disconnected_at__isnull=True):
        end = max(stale.connected_at, last_seen) if last_seen else stale.connected_at
        stale.disconnected_at = min(end, now)
        stale.reason = "Verbindung ohne Abmeldung verloren"
        stale.save(update_fields=["disconnected_at", "reason"])
    return ConnectorSession.objects.create(device_id=device_id, connected_at=now).pk


def close_session(session_id, code):
    code = int(code) if code is not None else None
    ConnectorSession.objects.filter(pk=session_id, disconnected_at__isnull=True).update(
        disconnected_at=timezone.now(), close_code=code, reason=CLOSE_REASONS.get(code, "")
    )


def outages(job, days=30, minimum=timedelta(minutes=2)):
    """Zeiten ohne Verbindung in den letzten ``days`` Tagen (Lücken zwischen Verbindungen, ab ``minimum``)."""
    since = timezone.now() - timedelta(days=days)
    sessions = list(
        ConnectorSession.objects.filter(device__job=job, device__status=ConnectorDevice.Status.ACTIVE)
        .filter(connected_at__gte=since - timedelta(days=1))
        .order_by("connected_at")
    )
    result = []
    for previous, current in pairwise(sessions):
        start = previous.disconnected_at
        if start and current.connected_at - start >= minimum and current.connected_at >= since:
            result.append(_gap(start, current.connected_at, previous))
    if sessions and sessions[-1].disconnected_at:
        last = sessions[-1]
        if timezone.now() - last.disconnected_at >= minimum:
            result.append(_gap(last.disconnected_at, None, last))
    return list(reversed(result))


def _gap(start, end, before):
    duration = ((end or timezone.now()) - start).total_seconds()
    return {
        "from": start,
        "to": end,
        "minutes": round(duration / 60),
        "reason": before.reason or (CLOSE_REASONS.get(before.close_code, "") if before.close_code else ""),
        "ongoing": end is None,
    }
