"""Lagerplätze = Lagerorte der Inventarverwaltung (ein Modell, eine Pflegestelle).

MPF kennt den Standort eines Stücks nur als Text (``<G>_STANDORT``, höchstens 30 Zeichen). Deshalb trägt das Stück
den Text (``Asset.location``) und zusätzlich die Verknüpfung zum Lagerort (``Asset.storage_location``), die aus dem
Text abgeleitet wird: Jeder Lagerort hat genau eine Bezeichnung (Pfad „Lager / Regal 3“, zu lang → nur der Name).
Wird ein Lagerort im Inventar umbenannt oder verschoben, ziehen die Stücke nach (``equipment/signals.py``).
Text aus MPF, zu dem es keinen Lagerort gibt, bleibt als Text stehen und lässt sich als Lagerort anlegen.
"""

import time

from django.db.models import Count, Max

from inventory.models import StorageLocation

MAX_LEN = 30  # <G>_STANDORT in MPF
TTL = 30  # Sekunden; im selben Prozess sofort per Signal ungültig, andere Prozesse (Gateway) spätestens danach

_cache: dict | None = None


def invalidate():
    global _cache
    _cache = None


def _base(loc, by_id):
    parts, node, seen = [], loc, set()
    while node is not None and node.pk not in seen:
        seen.add(node.pk)
        parts.append(node.name.strip())
        node = by_id.get(node.parent_id)
    path = " / ".join(reversed(parts))
    return path if len(path) <= MAX_LEN else loc.name.strip()[:MAX_LEN]


def labels():
    """``{Lagerort-ID: Bezeichnung}`` für alle Lagerorte (ohne persönliche Orte von Mitgliedern), eindeutig."""
    global _cache
    version = StorageLocation.objects.aggregate(n=Count("pk"), last=Max("pk"))
    if _cache is not None and (time.monotonic() - _cache["at"] > TTL or _cache["version"] != version):
        _cache = None
    if _cache is None:
        rows = list(StorageLocation.objects.filter(is_member=False).order_by("pk"))
        by_id = {loc.pk: loc for loc in rows}
        result, taken = {}, set()
        for loc in rows:
            base = _base(loc, by_id)
            name, n = base, 2
            while name.casefold() in taken:
                suffix = f" ({n})"
                name = f"{base[: MAX_LEN - len(suffix)]}{suffix}"
                n += 1
            taken.add(name.casefold())
            result[loc.pk] = name
        _cache = {
            "labels": result,
            "by_label": {v.casefold(): k for k, v in result.items()},
            "at": time.monotonic(),
            "version": version,
        }
    return _cache["labels"]


def match(text):
    """Lagerort-ID zu einem Standort-Text (oder ``None``)."""
    if not text or not text.strip():
        return None
    labels()
    return _cache["by_label"].get(" ".join(text.split()).casefold()) if _cache else None


def label_for(location_id):
    return labels().get(location_id, "")
