"""DJF annual report (Jahresmeldung) of one department, in the order of the DJF statistics portal.

Members are counted at the reference date (31.12.) from join dates, leave dates and the
department's movements; anonymized former members still count (gender, birth year and the
dates are kept). Ages of anonymized members are approximated from the birth year.

The leave date belongs to the member, movements belong to a department. ``_Periods`` brings both
together: when a member belonged to *this* department, with one join and one exit per period.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from members.models import Member, Status
from membership.models import AnnualReport, MembershipEvent, StatisticsProfile
from membership.services.lifecycle import best_exit
from membership.services.report_activities import apply_manual, compute_activities

Kind = MembershipEvent.Kind
GENDERS = {"male": "m", "female": "w", "diverse": "d"}
AGE_ROWS = (
    [("lt5", "unter 5 Jahre")] + [(str(age), f"{age} Jahre") for age in range(5, 19)] + [("gt18", "über 18 Jahre")]
)
MOVEMENT_ROWS = [
    ("joined_new", "Zugang neu"),
    ("joined_other_org", "Zugang andere Organisation"),
    ("joined_from_kf", "Zugang aus Kinderfeuerwehr"),
    ("exit_ea", "Abgang in die Einsatzabteilung"),
    ("exit_other", "Abgang sonstige"),
]
JOINS = ("joined_new", "joined_other_org", "joined_from_kf")
EXITS = ("exit_ea", "exit_other")
GONE = (Status.Category.LEFT, Status.Category.TRANSFERRED)
SUBJECT = "membership.annualreport"


def _counter():
    return {"m": 0, "w": 0, "d": 0, "total": 0}


def _add(counter, gender):
    counter[gender] += 1
    counter["total"] += 1


def _age(member, day):
    if member.birthday is None:
        return None
    if member.anonymized_at is not None:
        return day.year - member.birthday.year  # only the birth year is kept
    return day.year - member.birthday.year - ((day.month, day.day) < (member.birthday.month, member.birthday.day))


def _age_key(member, day):
    age = _age(member, day)
    if age is None:
        return None
    if age < 5:
        return "lt5"
    if age > 18:
        return "gt18"
    return str(age)


def _label(member):
    if member.anonymized_at is not None:
        return f"Ehemaliges Mitglied #{member.pk}"
    return f"{member.name} {member.lastname}".strip()


@dataclass
class _Period:
    """One stretch of membership in the department; without a movement the bare date counts."""

    entry: date | None
    join: MembershipEvent | None = None
    exit: date | None = None
    leave: MembershipEvent | None = None

    def covers(self, day):
        return self.entry is not None and self.entry <= day and (self.exit is None or self.exit > day)


def _without_undone(moves):
    """Drop opposite movements of the same day: a department removed by mistake and put back."""
    kept = []
    for move in moves:
        undone = kept and kept[-1].date == move.date and (kept[-1].kind in JOINS) != (move.kind in JOINS)
        if undone:
            kept.pop()
            continue
        kept.append(move)
    return kept


class _Periods:
    """When each member belonged to the department, from its movements and the member's dates."""

    def __init__(self, department, profile):
        excluded = {Status.Category.APPLICANT}
        if "passive" not in profile.include_status_categories:
            excluded.add(Status.Category.PASSIVE)
        self.department = department
        self.linked = set(Member.objects.filter(departments=department).values_list("pk", flat=True))
        moved = set(MembershipEvent.objects.filter(department=department).values_list("member_id", flat=True))
        self.members = list(
            Member.objects.filter(pk__in=self.linked | moved)
            .exclude(status__category__in=excluded)
            .select_related("status")
        )
        self.events = defaultdict(list)
        # Movements of the other departments too: they tell a transfer from a leave.
        for event in MembershipEvent.objects.filter(
            member_id__in=[member.pk for member in self.members], kind__in=JOINS + EXITS
        ).order_by("date", "pk"):
            self.events[event.member_id].append(event)
        self.stray_exits = {}
        self.of = {member.pk: self._build(member) for member in self.members}

    def _build(self, member):
        logged = [event for event in self.events[member.pk] if event.department_id == self.department.pk]
        moves = _without_undone(logged)
        left_at = member.left_at
        leave = self._leave(member)
        if self._only_filed_here(member, moves, leave):
            return []
        periods = self._walk(member, moves)
        if not periods and member.pk in self.linked:
            periods = [_Period(member.joined)]
        if left_at is not None:
            periods = [period for period in periods if period.entry is None or period.entry <= left_at]
        if not periods:
            return []
        self._close(member, periods[-1], leave)
        return periods

    def _leave(self, member):
        """The exit logged for the leave date, in whichever department it was logged."""
        if member.left_at is None:
            return None
        return best_exit([e for e in self.events[member.pk] if e.kind in EXITS and e.date == member.left_at])

    def _only_filed_here(self, member, moves, leave):
        """A former member who was put into this department only after leaving another one."""
        if leave is None:
            return False
        if any(move.kind in JOINS for move in moves):
            return all(move.date > member.left_at for move in moves if move.kind in JOINS)
        return not moves and leave.department_id not in (None, self.department.pk)

    def _walk(self, member, moves):
        periods = []
        for move in moves:
            running = periods[-1] if periods and periods[-1].exit is None else None
            if move.kind in JOINS:
                if running is None:
                    periods.append(_Period(move.date, join=move))
                continue
            if running is None and periods:
                # A second exit without a join in between is the same departure; the one on the
                # member's leave date is the real one.
                if move.date == member.left_at:
                    periods[-1].exit, periods[-1].leave = move.date, move
                continue
            if running is None:
                known = member.joined is not None and member.joined <= move.date
                running = _Period(member.joined if known else None)
                periods.append(running)
            running.exit, running.leave = move.date, move
        return periods

    def _close(self, member, period, leave):
        """Bring the last period in line with the member's leave date."""
        left_at = member.left_at
        if left_at is None:
            if period.exit is not None and member.pk in self.linked:
                self.stray_exits[member.pk] = period.exit
                period.exit = period.leave = None
            return
        if period.exit is None:
            period.exit, period.leave = left_at, leave
            return
        # Taken out of the department after leaving: the leave counts, not the later change.
        if leave is not None and left_at <= period.exit:
            period.exit, period.leave = left_at, leave

    def in_stock(self, member, day):
        return any(period.covers(day) for period in self.of[member.pk])

    def is_transfer(self, member, period):
        """Whether the exit is a move into another department instead of a leave."""
        if period.leave is None or period.exit == member.left_at:
            return False
        return any(
            event.kind in JOINS and event.date == period.exit and event.department_id != self.department.pk
            for event in self.events[member.pk]
        )


def _stock(periods, day, warnings=None):
    totals, ages, approximated = _counter(), {key: _counter() for key, _ in AGE_ROWS}, 0
    for member in periods.members:
        if not periods.in_stock(member, day):
            continue
        gender = GENDERS.get(member.gender)
        age_key = _age_key(member, day)
        if warnings is not None and gender is None:
            warnings.append({"member": member.pk, "name": _label(member), "message": "Geschlecht fehlt"})
        if warnings is not None and age_key is None:
            warnings.append({"member": member.pk, "name": _label(member), "message": "Geburtsdatum fehlt"})
        if gender is None:
            continue
        _add(totals, gender)
        if age_key is not None:
            _add(ages[age_key], gender)
        approximated += member.anonymized_at is not None
    return totals, ages, approximated


def _detail(member, gender, day, *, event=None, reason="", transfer=False):
    """One line behind a movement row: who, when, and whether a logged movement or a guess."""
    return {
        "member": member.pk,
        "name": _label(member),
        "gender": gender,
        "date": day.isoformat(),
        "event": event.pk if event else None,
        "source": "event" if event else "implicit",
        "exit_reason": reason,
        "transfer": transfer,
    }


def _movements(periods, year, warnings):
    """Joins and exits of the year, one per period so stock and movements agree. Join or leave
    dates without a recorded movement (older data) count as "neu" or "sonstige".

    ``details`` lists per row which member and which movement it counts, so the leadership can
    trace every number back to the member record.
    """
    rows = {key: _counter() for key, _ in MOVEMENT_ROWS}
    details = {key: [] for key, _ in MOVEMENT_ROWS}
    reasons = {value: 0 for value, _ in MembershipEvent.ExitReason.choices}
    for member in periods.members:
        gender = GENDERS.get(member.gender)
        if gender is None:
            continue
        for period in periods.of[member.pk]:
            if period.entry is not None and period.entry.year == year:
                _count_join(member, gender, period, rows, details, warnings)
            if period.exit is not None and period.exit.year == year:
                transfer = periods.is_transfer(member, period)
                _count_exit(member, gender, period, transfer, rows, reasons, details, warnings)
    for lines in details.values():
        lines.sort(key=lambda line: (line["date"], line["name"]))
    return rows, reasons, details


def _warn(warnings, member, message):
    warnings.append({"member": member.pk, "name": _label(member), "message": message})


def _count_join(member, gender, period, rows, details, warnings):
    kind = period.join.kind if period.join else Kind.JOINED_NEW
    _add(rows[kind], gender)
    details[kind].append(_detail(member, gender, period.entry, event=period.join))
    if period.join is None:
        _warn(warnings, member, "Eintritt ohne Zugangsart (als „neu“ gezählt)")


def _count_exit(member, gender, period, transfer, rows, reasons, details, warnings):
    event = period.leave
    kind = event.kind if event else Kind.EXIT_OTHER
    reason = event.exit_reason if event else ""
    _add(rows[kind], gender)
    details[kind].append(_detail(member, gender, period.exit, event=event, reason=reason, transfer=transfer))
    if kind != Kind.EXIT_OTHER:
        return
    if reason:
        reasons[reason] += 1
        return
    if event is None:
        _warn(warnings, member, "Austritt ohne Abgangsart und Grund")
        return
    _warn(warnings, member, "Wechsel in eine andere Abteilung ohne Grund" if transfer else "Abgang ohne Grund")


def _membership_warnings(periods, year, warnings):
    """Members whose stage, departments and movements contradict each other."""
    reference = date(year, 12, 31)
    for member in periods.members:
        stray = periods.stray_exits.get(member.pk)
        if stray is not None and stray.year == year:
            _warn(
                warnings,
                member,
                f"Abgang vom {stray:%d.%m.%Y} nicht gezählt: Das Mitglied gehört noch zur Abteilung",
            )
        if member.left_at is not None or not periods.in_stock(member, reference):
            continue
        if member.pk not in periods.linked:
            _warn(warnings, member, "Zählt noch mit, gehört aber nicht mehr zur Abteilung (kein Abgang erfasst)")
            continue
        if member.status is not None and member.status.category in GONE:
            _warn(warnings, member, f"Status „{member.status.name}“ ohne Austrittsdatum (zählt noch als Mitglied)")


def _previous(department, year, periods):
    snapshot = AnnualReport.objects.filter(department=department, year=year - 1, state=AnnualReport.State.FINAL).first()
    if snapshot is not None:
        return {**snapshot.data["members"], "source": "snapshot"}
    totals, _, _ = _stock(periods, date(year - 1, 12, 31))
    return {**totals, "source": "computed"}


def _checks(members, previous, movements, ages, reasons):
    checks = []
    for gender, label in (("m", "männlichen"), ("w", "weiblichen"), ("d", "diversen")):
        age_sum = sum(row[gender] for row in ages.values())
        checks.append(
            {
                "rule": f"age_{gender}",
                "ok": age_sum == members[gender],
                "message": f"Die Anzahl der {label} Mitglieder ({members[gender]}) entspricht der Summe der Altersstruktur ({age_sum}).",
            }
        )
        expected = (
            previous[gender]
            + sum(movements[key][gender] for key in JOINS)
            - sum(movements[key][gender] for key in EXITS)
        )
        checks.append(
            {
                "rule": f"balance_{gender}",
                "ok": expected == members[gender],
                "message": f"Vorjahr + Zugänge − Abgänge ({expected}) ergibt die {label} Mitglieder ({members[gender]}).",
            }
        )
    reason_sum = sum(reasons.values())
    checks.append(
        {
            "rule": "reasons",
            "ok": reason_sum == movements["exit_other"]["total"],
            "message": f"Die Gründe ({reason_sum}) ergeben die sonstigen Abgänge ({movements['exit_other']['total']}).",
        }
    )
    return checks


def compute(department, year):
    """The report numbers for ``department`` and ``year`` (not stored)."""
    profile, _ = StatisticsProfile.objects.get_or_create(department=department)
    reference = date(year, 12, 31)
    periods = _Periods(department, profile)
    warnings = []
    members, ages, approximated = _stock(periods, reference, warnings)
    movements, reasons, details = _movements(periods, year, warnings)
    _membership_warnings(periods, year, warnings)
    previous = _previous(department, year, periods)
    checks = _checks(members, previous, movements, ages, reasons)
    return {
        "year": year,
        "reference_date": reference.isoformat(),
        "organisation": {
            "name": department.name,
            "djf_org_id": profile.djf_org_id,
            "org_kind": profile.org_kind,
            "founded_on": profile.founded_on.isoformat() if profile.founded_on else None,
        },
        "members": members,
        "previous": previous,
        "movements": [{"key": key, "label": label, **movements[key]} for key, label in MOVEMENT_ROWS],
        "movement_details": details,
        "exit_reasons": [
            {"key": value, "label": label, "total": reasons[value]}
            for value, label in MembershipEvent.ExitReason.choices
        ],
        "age": [{"key": key, "label": label, **ages[key]} for key, label in AGE_ROWS],
        "checks": checks,
        "ok": all(check["ok"] for check in checks),
        "warnings": warnings,
        "approximated_ages": approximated,
        "suggestions": _suggestions(department, year),
        **compute_activities(department, year),
    }


def _suggestions(department, year):
    from departments.models import UserDepartmentRole
    from servicebook.models import Service

    return {
        "supervisors": UserDepartmentRole.objects.filter(department=department).values("user").distinct().count(),
        "services": Service.objects.filter(department=department, start__year=year).count(),
    }


def report_for(department, year):
    """The stored report if final, otherwise freshly computed with the saved manual values."""
    report = AnnualReport.objects.filter(department=department, year=year).first()
    if report is not None and report.state == AnnualReport.State.FINAL:
        return report, report.data
    data = compute(department, year)
    return report, apply_manual(data, report.manual if report else {})


def under_27(department, year):
    """Members of an Einsatzabteilung younger than 27 at the reference date."""
    profile, _ = StatisticsProfile.objects.get_or_create(department=department)
    reference, counts = date(year, 12, 31), _counter()
    periods = _Periods(department, profile)
    for member in periods.members:
        age, gender = _age(member, reference), GENDERS.get(member.gender)
        if gender is None or age is None or age >= 27 or not periods.in_stock(member, reference):
            continue
        _add(counts, gender)
    return counts


def save_manual(department, year, manual):
    """Store the values entered by hand; parts that are not in ``manual`` keep their values."""
    report, _ = AnnualReport.objects.get_or_create(
        department=department, year=year, defaults={"reference_date": date(year, 12, 31)}
    )
    if report.state == AnnualReport.State.FINAL:
        raise ValidationError({"detail": "Die Jahresmeldung ist festgeschrieben."})
    report.manual = {**report.manual, **manual}
    report.save(update_fields=["manual", "updated_at"])
    return report


def finalize(department, year, *, by=None):
    """Freeze and seal the numbers; later corrections of members no longer change this year."""
    from admissions.models import Seal
    from admissions.services import seal as seal_service

    with transaction.atomic():
        report, _ = AnnualReport.objects.select_for_update().get_or_create(
            department=department, year=year, defaults={"reference_date": date(year, 12, 31)}
        )
        if report.state == AnnualReport.State.FINAL:
            raise ValidationError({"detail": "Die Jahresmeldung ist bereits festgeschrieben."})
        if date(year, 12, 31) >= timezone.localdate():
            raise ValidationError({"detail": "Festschreiben ist erst nach dem Stichtag möglich."})
        data = compute(department, year)
        # The trace names members; it helps while preparing, the sealed numbers do not need it.
        data.pop("movement_details", None)
        apply_manual(data, report.manual)
        report.data = data
        report.state = AnnualReport.State.FINAL
        report.finalized_at = timezone.now()
        report.finalized_by = by
        report.save()
        seal_service.seal(subject_type=SUBJECT, subject_id=report.pk, kind=Seal.Kind.ANNUAL_REPORT, content=data)
    return report
