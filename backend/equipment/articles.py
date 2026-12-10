"""Artikel: Basisdaten vieler Stücke, Vorschläge aus dem Bestand und der Bestandsbaum.

Der Artikel ist nur im JF Manager. Seine gemeinsamen Felder werden in jedes Stück geschrieben (einzeln gespeichert,
damit der Abgleich jedes Stück nach MPF schreibt) - in MPF gibt es weiter alle Stücke vollständig.
"""

from collections import defaultdict
from datetime import date, timedelta

from django.db import transaction

from equipment import locations
from equipment.models import Article, Asset, InspectionSchedule

DUE_DAYS = 30


def propagate(article, assets=None):
    """Gemeinsame Felder des Artikels in seine Stücke schreiben; gibt die Zahl geänderter Stücke zurück."""
    changed = 0
    for asset in assets if assets is not None else article.assets.all():
        fields = [
            f
            for f in Article.SHARED_FIELDS
            if _value(article, f) is not None and getattr(asset, f) != _value(article, f)
        ]
        if asset.article_id != article.pk:
            asset.article = article
            fields.append("article")
        if not fields:
            continue
        for field in fields:
            if field != "article":
                setattr(asset, field, _value(article, field))
        asset.save(update_fields=[*fields, "updated_at"])
        changed += 1
    return changed


def _value(article, field):
    value = getattr(article, field)
    return None if value in (None, "") else value


def assign(article, assets):
    with transaction.atomic():
        return propagate(article, [a for a in assets if a.group_id == article.group_id])


def _key(asset):
    return (asset["group_id"], asset["name"].strip(), asset["model"].strip(), asset["manufacturer"].strip())


def suggestions(qs):
    """Artikel-Vorschläge: Stücke ohne Artikel mit gleicher Gruppe, Bezeichnung, Typ und Hersteller."""
    rows = (
        qs.filter(article__isnull=True)
        .exclude(status=Asset.Status.RETIRED)
        .values("id", "group_id", "group__code", "group__name", "name", "model", "manufacturer", "category", "size")
    )
    groups = defaultdict(list)
    for row in rows:
        groups[_key(row)].append(row)
    result = []
    for (group_id, name, model, manufacturer), items in groups.items():
        if not name:
            continue
        sizes = sorted({i["size"] for i in items if i["size"]})
        categories = sorted({i["category"] for i in items if i["category"]})
        result.append(
            {
                "key": f"{group_id}|{name}|{model}|{manufacturer}",
                "group": {"id": group_id, "code": items[0]["group__code"], "name": items[0]["group__name"]},
                "name": name,
                "model": model,
                "manufacturer": manufacturer,
                "category": categories[0] if len(categories) == 1 else "",
                "count": len(items),
                "sizes": sizes,
                "assets": [i["id"] for i in items],
            }
        )
    result.sort(key=lambda s: (s["group"]["code"], -s["count"], s["name"].lower()))
    return result


def adopt(qs, keys=None):
    """Vorschläge als Artikel anlegen (alle oder die genannten) und die Stücke zuordnen."""
    created = linked = 0
    with transaction.atomic():
        for suggestion in suggestions(qs):
            if keys is not None and suggestion["key"] not in keys:
                continue
            article = Article.objects.filter(
                group_id=suggestion["group"]["id"],
                name=suggestion["name"],
                model=suggestion["model"],
                manufacturer=suggestion["manufacturer"],
            ).first()
            if article is None:
                article = Article.objects.create(
                    group_id=suggestion["group"]["id"],
                    name=suggestion["name"],
                    model=suggestion["model"],
                    manufacturer=suggestion["manufacturer"],
                    category=suggestion["category"],
                )
                created += 1
            linked += propagate(article, Asset.objects.filter(pk__in=suggestion["assets"]))
    return {"created": created, "linked": linked}


# --- Baum ---------------------------------------------------------------------------------------------


def _node(key, label, ids, filters, children=None, kind="", *, due_ids, overdue_ids):
    return {
        "key": key,
        "label": label,
        "kind": kind,
        "count": len(ids),
        "due": len(ids & due_ids),
        "overdue": len(ids & overdue_ids),
        "filter": filters,
        "children": children or [],
    }


def _due_sets(asset_ids, today):
    soon, overdue = set(), set()
    for asset_id, due in InspectionSchedule.objects.filter(
        asset_id__in=asset_ids, due_date__lte=today + timedelta(days=DUE_DAYS)
    ).values_list("asset_id", "due_date"):
        soon.add(asset_id)
        if due < today:
            overdue.add(asset_id)
    return soon, overdue


def tree(qs, mode="article", today=None):
    """Baum für den Bestand: nach Artikel (Gruppe → Artikel → Größe), Raum oder Fahrzeug (→ Geräteraum).

    ``qs`` sind die sichtbaren, nicht ausgesonderten Stücke. Jeder Knoten trägt die Filter, mit denen die Liste
    genau seine Stücke zeigt.
    """
    today = today or date.today()
    rows = list(
        qs.values(
            "id",
            "group_id",
            "group__code",
            "group__name",
            "group__kind",
            "group__sort_order",
            "article_id",
            "name",
            "size",
            "location",
            "member_id",
            "vehicle_id",
            "vehicle__name",
            "compartment",
        )
    )
    ids = {r["id"] for r in rows}
    due_ids, overdue_ids = _due_sets(ids, today)
    node = lambda *a, **k: _node(*a, due_ids=due_ids, overdue_ids=overdue_ids, **k)  # noqa: E731
    if mode == "room":
        return _room_tree(rows, node)
    if mode == "vehicle":
        return _vehicle_tree(rows, node)
    return _article_tree(rows, node)


def _sized(rows, key, base_filter, node):
    by_size = defaultdict(set)
    for r in rows:
        by_size[r["size"] or ""].add(r["id"])
    if len(by_size) < 2 and "" in by_size:
        return []
    return [
        node(f"{key}|s:{size}", size or "ohne Größe", members, {**base_filter, "size": size or "-"}, kind="size")
        for size, members in sorted(by_size.items(), key=lambda item: _size_order(item[0]))
    ]


def _size_order(size):
    known = ["XXS", "XS", "S", "M", "L", "XL", "XXL", "3XL", "4XL"]
    upper = size.upper()
    base = upper.replace(" ", "-").split("-")[0]  # „M-3“, „XL 2“ → nach M bzw. XL
    if base in known:
        return (0, known.index(base), upper)
    digits = "".join(ch for ch in size if ch.isdigit())
    return (1, int(digits) if digits else 9999, size) if size else (2, 0, "")


def _article_tree(rows, node):
    articles = {a.pk: a for a in Article.objects.filter(pk__in={r["article_id"] for r in rows if r["article_id"]})}
    groups = defaultdict(list)
    for r in rows:
        groups[(r["group__sort_order"], r["group__code"], r["group__name"])].append(r)
    result = []
    for (_order, code, name), items in sorted(groups.items()):
        by_article, loose = defaultdict(list), defaultdict(list)
        for r in items:
            (by_article[r["article_id"]] if r["article_id"] else loose[r["name"].strip()]).append(r)
        children = []
        for article_id, members in by_article.items():
            article = articles[article_id]
            key = f"a:{article_id}"
            flt = {"article": str(article_id)}
            children.append(
                node(
                    key, str(article), {m["id"] for m in members}, flt, _sized(members, key, flt, node), kind="article"
                )
            )
        for label, members in loose.items():
            key = f"n:{code}:{label}"
            flt = {"group": code, "article": "-", "name": label}
            children.append(
                node(
                    key,
                    label or "ohne Bezeichnung",
                    {m["id"] for m in members},
                    flt,
                    _sized(members, key, flt, node),
                    kind="name",
                )
            )
        children.sort(key=lambda c: c["label"].lower())
        result.append(node(f"g:{code}", name, {r["id"] for r in items}, {"group": code}, children, kind="group"))
    return result


def _room_tree(rows, node):
    stored = [r for r in rows if not r["member_id"] and not r["vehicle_id"]]
    by_room = defaultdict(list)
    for r in stored:
        by_room[r["location"]].append(r)
    result = []
    # Lagerorte der Inventarverwaltung mit Stücken, danach Standorte, die nur als Text stehen (z. B. aus MPF)
    names = [n for n in sorted(locations.labels().values(), key=str.casefold) if n in by_room]
    for name in names + sorted(n for n in by_room if n and n not in names):
        members = by_room.get(name, [])
        children = _group_children(members, {"room": name}, f"r:{name}", node)
        result.append(node(f"r:{name}", name, {m["id"] for m in members}, {"room": name}, children, kind="room"))
    for key, label, flt, members in (
        ("r:-", "Ohne Ort", {"place": "none"}, by_room.get("", [])),
        ("p:member", "Bei Personen", {"place": "member"}, [r for r in rows if r["member_id"]]),
    ):
        if members:
            result.append(
                node(key, label, {m["id"] for m in members}, flt, _group_children(members, flt, key, node), kind="room")
            )
    return result


def _group_children(rows, base, key, node):
    groups = defaultdict(list)
    for r in rows:
        groups[(r["group__sort_order"], r["group__code"], r["group__name"])].append(r)
    return [
        node(f"{key}|g:{code}", name, {m["id"] for m in members}, {**base, "group": code}, kind="group")
        for (_order, code, name), members in sorted(groups.items())
    ]


def _vehicle_tree(rows, node):
    loaded = defaultdict(list)
    for r in rows:
        if r["vehicle_id"]:
            loaded[(r["vehicle__name"] or "", r["vehicle_id"])].append(r)
    result = []
    for (name, vehicle_id), members in sorted(loaded.items()):
        by_comp = defaultdict(list)
        for m in members:
            by_comp[m["compartment"]].append(m)
        children = [
            node(
                f"v:{vehicle_id}|c:{comp}",
                f"Geräteraum {comp}" if comp else "ohne Geräteraum",
                {m["id"] for m in items},
                {"vehicle": str(vehicle_id), "compartment": comp or "-"},
                kind="compartment",
            )
            for comp, items in sorted(by_comp.items(), key=lambda item: (item[0] == "", item[0]))
        ]
        result.append(
            node(
                f"v:{vehicle_id}",
                name,
                {m["id"] for m in members},
                {"vehicle": str(vehicle_id)},
                children,
                kind="vehicle",
            )
        )
    return result
