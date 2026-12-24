"""Wer ist für eine Ehrung oder Beförderung fällig?

Stichtag ist der 31.12. des gewählten Jahres (Ehrungen werden üblicherweise für ein Jahr geplant).
Jede Regel liefert Prüfpunkte (erfüllt / nicht erfüllt / nicht prüfbar). „Fällig“ = alle prüfbaren Punkte erfüllt;
„im Folgejahr“ = nur Zeitbedingungen (Dienstjahre, Jahre im Dienstgrad, Alter) fehlen um höchstens ein Jahr.
"""

from dataclasses import dataclass, field
from datetime import date

from awards.models import AwardRule

DEPARTMENT_KIND = {"PER": "einsatz", "JUG": "jugend", "KIN": "kinder"}
HONOUR_TYPE = "Ehrung"
RANK_TYPE = "Dienstgrad"
POSITION_TYPE = "Dienststellung"


@dataclass
class Check:
    label: str
    ok: bool | None  # None = nicht prüfbar (fehlende Daten oder unbekannte Bedingung)
    timed_gap: int | None = None  # fehlende Jahre bei Zeitbedingungen


@dataclass
class Proposal:
    member: object
    rule: AwardRule
    checks: list[Check] = field(default_factory=list)

    @property
    def status(self):
        failed = [c for c in self.checks if c.ok is False]
        if not failed:
            # fehlt eine Zeitangabe (Eintritt, Geburtstag, Dienstgrad seit), lässt sich nichts sagen
            return "incomplete" if any(c.ok is None and "fehlt" in c.label for c in self.checks) else "due"
        if all(c.timed_gap is not None and c.timed_gap <= 1 for c in failed):
            return "next_year"
        return "open"


def full_years(start, end):
    if start is None or end is None or end < start:
        return 0
    return end.year - start.year - ((end.month, end.day) < (start.month, start.day))


def _add_years(day, years):
    try:
        return day.replace(year=day.year + years)
    except ValueError:  # 29.02.
        return day.replace(year=day.year + years, day=28)


@dataclass
class MemberFacts:
    honours: set
    ranks: list  # [(Titel, ab)]
    positions: set
    courses: list  # Namen der Lehrgänge
    groups: set  # Gruppennamen, casefold


def facts_for(member):
    honours, ranks, positions = set(), [], set()
    for event in member.event_set.all():
        type_name = event.type.name if event.type_id else ""
        title = (event.title or "").strip()
        if type_name == HONOUR_TYPE and title:
            honours.add(title.casefold())
        elif type_name == RANK_TYPE and title:
            ranks.append((title, event.datetime))
        elif type_name == POSITION_TYPE and title and event.end_date is None:
            positions.add(title.casefold())
    courses = [q.type.name for q in member.qualifications.all() if q.type.category == "course"]
    return MemberFacts(honours, ranks, positions, courses, {g.name.casefold() for g in member.groups.all()})


def _conditions(rule, facts):
    checks = []
    for condition in rule.conditions or []:
        category = str(condition.get("category") or "").strip()
        value = str(condition.get("value") or "").strip()
        require = condition.get("type") != "exclude"
        if category == "Ehrung":
            has = value.casefold() in facts.honours
            checks.append(Check(f"{'hat' if require else 'hat nicht'} Ehrung „{value}“", has if require else not has))
        elif category == "Einheit":
            has = value.casefold() in facts.groups
            label = f"Einheit „{value}“" if require else f"nicht in Einheit „{value}“"
            checks.append(Check(label, has if require else not has))
        else:
            checks.append(
                Check(f"{'Voraussetzung' if require else 'Ausnahme'} „{category}: {value}“ (nicht prüfbar)", None)
            )
    return checks


def evaluate(rule, member, facts, reference):
    """Prüfpunkte einer Regel für ein Mitglied; ``None`` = Regel passt nicht (schon erreicht, anderer Dienstgrad …)."""
    age = full_years(member.birthday, reference) if member.birthday else None
    if rule.kind == AwardRule.Kind.HONOUR:
        if rule.name.casefold() in facts.honours:
            return None
        checks = []
        if rule.years_of_service:
            start = member.joined
            if start and member.birthday and rule.service_from_age:
                start = max(start, _add_years(member.birthday, rule.service_from_age))
            if start is None:
                checks.append(Check(f"{rule.years_of_service} Dienstjahre (Eintrittsdatum fehlt)", None))
            else:
                years = full_years(start, reference)
                gap = rule.years_of_service - years
                checks.append(Check(f"{years} von {rule.years_of_service} Dienstjahren", gap <= 0, max(gap, 0) or None))
        checks += _conditions(rule, facts)
        return checks

    # Beförderung
    rank = (member.rank or "").strip()
    if rank.casefold() == rule.name.casefold():
        return None
    if rule.gender and member.gender and member.gender != rule.gender:
        return None
    if rule.previous_rank and rank.casefold() != rule.previous_rank.casefold():
        return None
    if not rule.previous_rank and rank:
        return None  # Eingangsdienstgrad: nur für Mitglieder ohne Dienstgrad
    checks = []
    if rule.years_in_rank:
        since = max((day for title, day in facts.ranks if title.casefold() == rank.casefold()), default=None)
        if since is None:
            checks.append(Check(f"{rule.years_in_rank} Jahre als {rank or 'bisher'} (Datum fehlt)", None))
        else:
            years = full_years(since, reference)
            gap = rule.years_in_rank - years
            checks.append(Check(f"{years} von {rule.years_in_rank} Jahren als {rank}", gap <= 0, max(gap, 0) or None))
    if rule.years_of_service:
        if member.joined is None:
            checks.append(Check(f"{rule.years_of_service} Dienstjahre (Eintrittsdatum fehlt)", None))
        else:
            years = full_years(member.joined, reference)
            gap = rule.years_of_service - years
            checks.append(Check(f"{years} von {rule.years_of_service} Dienstjahren", gap <= 0, max(gap, 0) or None))
    if rule.min_age:
        if age is None:
            checks.append(Check(f"mindestens {rule.min_age} Jahre alt (Geburtstag fehlt)", None))
        else:
            gap = rule.min_age - age
            checks.append(Check(f"{age} Jahre alt (mindestens {rule.min_age})", gap <= 0, max(gap, 0) or None))
    for name, count, label in (
        (rule.required_course, rule.course_count, "Pflichtlehrgang"),
        (rule.other_course, rule.other_course_count, "Lehrgang"),
    ):
        if not name and not count:
            continue
        matching = [c for c in facts.courses if not name or name.casefold() in c.casefold()]
        needed = count or 1
        text = f"{label} „{name}“" if name else f"{needed} Lehrgänge"
        checks.append(Check(f"{text}: {len(matching)} von {needed}", len(matching) >= needed))
    if rule.position:
        checks.append(Check(f"Dienststellung „{rule.position}“", rule.position.casefold() in facts.positions))
    checks += _conditions(rule, facts)
    return checks


def proposals(members, rules, reference=None):
    """Alle zutreffenden Regeln je Mitglied (Mitglieder mit ``event_set``, ``qualifications`` und ``group`` vorgeladen)."""
    reference = reference or date(date.today().year, 12, 31)
    result = []
    for member in members:
        facts = facts_for(member)
        kinds = {d.kind for d in member.departments.all()}
        for rule in rules:
            if DEPARTMENT_KIND.get(rule.person_kind, "einsatz") not in kinds:
                continue
            checks = evaluate(rule, member, facts, reference)
            if checks is not None:
                result.append(Proposal(member, rule, checks))
    return result
