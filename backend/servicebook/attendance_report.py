"""Attendance evaluation per period for members and team: rates, hours, monthly course, trend, warnings and entries."""

from datetime import date

from django.db.models import Q
from django.utils import timezone

from departments.models import Department
from members.models import Group, Member
from servicebook.linked_people import drop_double_staff_rows
from servicebook.models import Attendance, StaffAttendance
from users.people import person_accounts

# Warning thresholds; rates are fractions of recorded entries (present, excused, absent).
LOW_RATE = 0.5
LOW_RATE_MIN_RECORDS = 4
DECLINE_POINTS = 25
DECLINE_MIN_RECORDS_PER_HALF = 4
MISSED_STREAK = 3

STATE_KEYS = {"A": "present", "E": "excused", "F": "absent"}
NO_ENTRY = "-"


def default_period(today: date | None = None) -> tuple[date, date]:
    """The last twelve months including the current one."""
    today = today or timezone.localdate()
    year, month = today.year, today.month - 11
    if month < 1:
        year, month = year - 1, month + 12
    return date(year, month, 1), today


def month_keys(date_from: date, date_to: date) -> list[str]:
    keys = []
    year, month = date_from.year, date_from.month
    while (year, month) <= (date_to.year, date_to.month):
        keys.append(f"{year:04d}-{month:02d}")
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return keys


def _rate(present: int, recorded: int) -> float | None:
    return round(100 * present / recorded, 1) if recorded else None


def _counts() -> dict:
    return {"present": 0, "excused": 0, "absent": 0, "recorded": 0}


def _add(counts: dict, state: str) -> None:
    counts[STATE_KEYS[state]] += 1
    counts["recorded"] += 1


def _breakdown(rows) -> list[dict]:
    """Rates per label (place, group, department); ``rows`` are (key, label, counts)."""
    return [
        {"id": key, "name": label, **counts, "rate": _rate(counts["present"], counts["recorded"])}
        for key, label, counts in rows
    ]


def _person_row(person_id, full_name, records, months) -> dict:
    """Evaluate one person's records, given as (start, hours, month, state) sorted by start."""
    counts = _counts()
    hours = 0.0
    per_month = {key: _counts() for key in months}
    # Trend compares the person's earlier and later half of entries, not calendar halves,
    # so someone with few early entries is not judged on them alone.
    previous, recent = _counts(), _counts()
    half = len(records) // 2
    for index, (_start, service_hours, month, state) in enumerate(records):
        _add(counts, state)
        _add(per_month[month], state)
        _add(previous if index < half else recent, state)
        if state == "A":
            hours += service_hours

    streak = 0
    for *_, state in reversed(records):
        if state == "A":
            break
        streak += 1

    rate = _rate(counts["present"], counts["recorded"])
    trend = None
    if previous["recorded"] >= DECLINE_MIN_RECORDS_PER_HALF and recent["recorded"] >= DECLINE_MIN_RECORDS_PER_HALF:
        previous_rate = _rate(previous["present"], previous["recorded"])
        recent_rate = _rate(recent["present"], recent["recorded"])
        trend = {"previous": previous_rate, "recent": recent_rate, "delta": round(recent_rate - previous_rate, 1)}

    warnings = []
    if counts["recorded"] >= LOW_RATE_MIN_RECORDS and counts["present"] < LOW_RATE * counts["recorded"]:
        warnings.append("low_rate")
    if trend and trend["delta"] <= -DECLINE_POINTS:
        warnings.append("declining")
    if streak >= MISSED_STREAK:
        warnings.append("missed_in_a_row")

    return {
        "id": person_id,
        "full_name": full_name,
        **counts,
        "rate": rate,
        "hours": round(hours, 2),
        "months": [_rate(per_month[key]["present"], per_month[key]["recorded"]) for key in months],
        "trend": trend,
        "missed_in_a_row": streak,
        "warnings": warnings,
    }


def _group_report(rows, months, names, services, member_groups=None) -> dict:
    """Aggregate (person_id, service_id, state) rows into per-person results and a group summary."""
    member_groups = member_groups or {}
    states_by_person = {}
    month_totals = {key: _counts() for key in months}
    per_service = {service["id"]: _counts() for service in services}
    per_place, per_group, per_department = {}, {}, {}
    totals = _counts()
    by_id = {service["id"]: service for service in services}
    for person_id, service_id, state in rows:
        if state not in STATE_KEYS or person_id not in names:
            continue
        service = by_id[service_id]
        states_by_person.setdefault(person_id, {})[service_id] = state
        targets = [
            totals,
            month_totals[service["month"]],
            per_service[service_id],
            per_place.setdefault(service["place"], _counts()),
            per_department.setdefault(service["department"], _counts()),
        ]
        # Someone in several groups counts in each of them.
        targets += [per_group.setdefault(group, _counts()) for group in member_groups.get(person_id, ())]
        for counts in targets:
            _add(counts, state)

    people = []
    for person_id, (full_name, list_name) in names.items():
        states = states_by_person.get(person_id)
        if not states:
            continue
        records = [
            (service["start"], service["hours"], service["month"], states[service["id"]])
            for service in services
            if service["id"] in states
        ]
        row = _person_row(person_id, full_name, records, months)
        row["list_name"] = list_name
        row["groups"] = [name for _pk, name in member_groups.get(person_id, ())]
        # One character per service, in the order of ``services.items``.
        row["entries"] = "".join(states.get(service["id"], NO_ENTRY) for service in services)
        people.append(row)

    department_names = dict(Department.objects.filter(pk__in=per_department).values_list("pk", "name"))
    return {
        "summary": {
            **totals,
            "rate": _rate(totals["present"], totals["recorded"]),
            "hours": round(sum(row["hours"] for row in people), 2),
            "people": len(people),
            "with_warnings": sum(1 for row in people if row["warnings"]),
        },
        "months": [
            {
                "month": key,
                **month_totals[key],
                "rate": _rate(month_totals[key]["present"], month_totals[key]["recorded"]),
            }
            for key in months
        ],
        "services": [{"present": counts["present"], "recorded": counts["recorded"]} for counts in per_service.values()],
        "places": _breakdown(
            (place or None, place, counts)
            for place, counts in sorted(per_place.items(), key=lambda item: (not item[0], item[0].casefold()))
        ),
        "groups": _breakdown(
            (pk, name, counts)
            for (pk, name), counts in sorted(per_group.items(), key=lambda item: item[0][1].casefold())
        ),
        "departments": _breakdown(
            sorted(
                ((pk, department_names.get(pk, ""), counts) for pk, counts in per_department.items()),
                key=lambda row: (row[0] is None, row[1].casefold()),
            )
        ),
        "people": people,
    }


def _service_items(services) -> list[dict]:
    items = []
    fields = ("pk", "start", "end", "topic", "place", "department_id", "restricted")
    for pk, start, end, topic, place, department_id, restricted in services.order_by("start", "pk").values_list(
        *fields
    ):
        local_start = timezone.localtime(start)
        items.append(
            {
                "id": pk,
                "start": local_start,
                "month": local_start.strftime("%Y-%m"),
                "hours": max(0.0, (end - start).total_seconds() / 3600),
                "topic": (topic or "").strip(),
                "place": " ".join((place or "").split()),
                "department": department_id,
                "restricted": restricted,
            }
        )
    return items


def _member_groups(member_ids, services) -> dict[int, list[tuple[int, str]]]:
    """Today's groups per member; there is no history. Groups of departments outside the report stay out."""
    departments = {service["department"] for service in services}
    rows = (
        Group.objects.filter(members__in=member_ids)
        .filter(Q(department_id__in=departments - {None}) | Q(department__isnull=True))
        .order_by("name", "pk")
        .values_list("members", "pk", "name")
    )
    result = {}
    for member_id, group_id, name in rows:
        result.setdefault(member_id, []).append((group_id, name))
    return result


def attendance_report(services, date_from: date, date_to: date, group_id: int | None = None) -> dict:
    """Build the evaluation for already permission-scoped services within the period.

    ``group_id`` limits the members to today's members of one group; the team has no groups.
    """
    items = _service_items(services.filter(start__date__gte=date_from, start__date__lte=date_to))
    months = month_keys(date_from, date_to)
    service_ids = [item["id"] for item in items]

    member_rows = list(
        # Hidden services are not meant for members and never lower or raise their rate (issue #57).
        Attendance.objects.filter(service_id__in=service_ids, service__restricted=False).values_list(
            "person_id", "service_id", "state"
        )
    )
    staff_rows = list(
        StaffAttendance.objects.filter(service_id__in=service_ids).values_list("person_id", "service_id", "state")
    )
    # A linked person recorded in both lists for one service (older data) counts once, as participant.
    staff_rows = drop_double_staff_rows(member_rows, staff_rows)
    member_ids = {row[0] for row in member_rows}
    member_groups = _member_groups(member_ids, items)
    group_options = sorted(
        {group for groups in member_groups.values() for group in groups}, key=lambda g: g[1].casefold()
    )
    if group_id is not None:
        member_ids = {pk for pk, groups in member_groups.items() if any(group[0] == group_id for group in groups)}
        # Compare nothing but the chosen group, also for people in several groups.
        member_groups = {pk: [g for g in member_groups[pk] if g[0] == group_id] for pk in member_ids}
    # Names in display order; inactive accounts keep their history, the system account never appears.
    member_names = {
        member.pk: (member.get_full_name(), _list_name(member.lastname, member.name))
        for member in Member.objects.filter(pk__in=member_ids).order_by("lastname", "name")
    }
    staff_names = {
        user.pk: (user.get_full_name() or user.username, _list_name(user.last_name, user.first_name) or user.username)
        for user in person_accounts(active_only=False)
        .filter(pk__in={row[0] for row in staff_rows})
        .order_by("last_name", "first_name", "username")
    }

    return {
        "period": {
            "date_from": date_from.isoformat(),
            "date_to": date_to.isoformat(),
        },
        "groups": [{"id": pk, "name": name} for pk, name in group_options],
        "services": {
            "count": len(items),
            "hours": round(sum(item["hours"] for item in items), 2),
            "items": [
                {
                    "id": item["id"],
                    "start": item["start"].isoformat(),
                    "hours": round(item["hours"], 2),
                    "topic": item["topic"],
                    "place": item["place"],
                    "department": item["department"],
                    "restricted": item["restricted"],
                }
                for item in items
            ],
        },
        "thresholds": {
            "low_rate": round(LOW_RATE * 100),
            "low_rate_min_records": LOW_RATE_MIN_RECORDS,
            "decline_points": DECLINE_POINTS,
            "missed_in_a_row": MISSED_STREAK,
        },
        "members": _group_report(member_rows, months, member_names, items, member_groups),
        "staff": _group_report(staff_rows, months, staff_names, items),
    }


def _list_name(last_name, first_name) -> str:
    return ", ".join(part for part in (last_name, first_name) if part)
