"""PowerPoint slides for the talk about the year: the numbers of the annual report, attendance and
qualifications as editable charts, with speaker notes.

The slides are shown to an audience and passed on, so they carry sums only: no names, no exit
reasons, and nothing that singles out one young person (see ``_people``). Slides without data are
left out instead of showing zeros.
"""

from collections import Counter
from datetime import date

from django.utils import timezone
from dynamic_preferences.registries import global_preferences_registry

from jf_manager_backend.branding import DEFAULT_TITLE, brand_color
from membership.models import AnnualReport
from membership.services import annual_slides_design as design
from membership.services.annual_report import EXITS, JOINS
from qualifications.models import Qualification
from servicebook.attendance_report import attendance_report

MONTHS = ("Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez")
MOVEMENT_LABELS = {
    "joined_new": "Neu dabei",
    "joined_other_org": "Von anderer Wehr",
    "joined_from_kf": "Aus der Kinderfeuerwehr",
    "exit_ea": "In die Einsatzabteilung",
    "exit_other": "Andere Abgänge",
}
MIN_YEARS, MAX_YEARS = 3, 8
MAX_QUALIFICATIONS, MAX_ACTIVITIES = 7, 6
# A share is only meaningful, and only harmless for the individual, in a group of this size.
MIN_MEMBERS_FOR_SHARE = 5


# ── Numbers ─────────────────────────────────────────────────────────────────
def _attendance(services, year):
    """Evaluation of one year up to today; hidden services never reach the slides."""
    first, last = date(year, 1, 1), min(date(year, 12, 31), timezone.localdate())
    if last < first:
        return None
    report = attendance_report(services.filter(restricted=False), first, last)
    return report if report["services"]["count"] else None


def _qualifications(department, year):
    names = Qualification.objects.filter(member__departments=department, date_acquired__year=year).values_list(
        "type__name", flat=True
    )
    return Counter(names).most_common()


def _history(department, data):
    """Members per year: finalized reports, the previous year and this one."""
    year = data["year"]
    finals = AnnualReport.objects.filter(department=department, state=AnnualReport.State.FINAL, year__lt=year)
    totals = {report.year: report.data["members"]["total"] for report in finals}
    totals.setdefault(year - 1, data["previous"]["total"])
    totals[year] = data["members"]["total"]
    return sorted(totals.items())[-MAX_YEARS:]


# ── Wording ─────────────────────────────────────────────────────────────────
def _number(value, digits=0):
    text = f"{value:,.{digits}f}"
    return text.replace(",", " ").replace(".", ",").replace(" ", ".")


def _decimal(value):
    """One decimal place, but no „19,0“."""
    return _number(value, 0 if round(value, 1) == round(value) else 1)


def _count(value, one, many):
    return f"{_number(value)} {one if value == 1 else many}"


def _versus(now, before, year):
    if now == before:
        return f"genauso viele wie {year - 1}"
    return f"{abs(now - before)} {'mehr' if now > before else 'weniger'} als {year - 1}"


def _hours(report):
    """Hours people actually spent, summed over everybody present."""
    return round(report["summary"]["hours"])


class _Deck:
    def __init__(self, department, data, attendance, previous_attendance, qualifications, logo):
        preferences = global_preferences_registry.manager()
        self.department, self.data = department, data
        self.attendance, self.previous_attendance = attendance, previous_attendance
        self.qualifications = qualifications
        self.year = data["year"]
        self.members_label = preferences["general__member_label"] or "Mitglieder"
        self.staff_label = preferences["general__staff_label"] or "Betreuende"
        self.movements = {row["key"]: row["total"] for row in data["movements"]}
        self.organisation = preferences["general__title"] or DEFAULT_TITLE
        self.presentation = design.new_presentation(
            brand_color(preferences["general__brand_color"]),
            self.organisation,
            f"Jahresbericht {self.year} · {department.name}",
            logo,
        )
        self.presentation.core_properties.title = f"Jahresbericht {self.year} – {department.name}"
        self.presentation.core_properties.author = self.organisation

    def build(self):
        for part in (
            self._cover,
            self._figures,
            self._changes,
            self._years,
            self._people,
            self._participation,
            self._highlights,
            self._achievements,
            self._activities,
            self._outlook,
            self._thanks,
        ):
            part()
        return design.to_bytes(self.presentation)

    def _slide(self, title, notes, layout=design.CONTENT_LAYOUT, kicker=""):
        return design.add_slide(self.presentation, layout, title, notes, kicker)

    def _supervisors(self):
        manual = (self.data.get("manual") or {}).get("supervisors") or {}
        return manual.get("total") or 0

    def _cover(self):
        today = timezone.localdate()
        running = today <= date(self.year, 12, 31)
        slide = self._slide(
            f"Jahresbericht {self.year}",
            "Die Zeichnung lässt sich löschen und durch ein Gruppenfoto ersetzen. Folien, die nicht passen, einfach "
            "löschen. Alle Diagramme lassen sich über „Daten bearbeiten“ ändern.",
            design.TITLE_LAYOUT,
            self.department.name,
        )
        design.add_illustration(slide, "jugendfeuerwehr", 6.75, 1.35, 6.3)
        design.fill(
            slide,
            design.SUBTITLE,
            f"Stand {today:%d.%m.%Y}" if running else f"1. Januar bis 31. Dezember {self.year}",
        )

    def _figures(self):
        members = self.data["members"]["total"]
        cards = []
        if self.attendance:
            services, group = self.attendance["services"], self.attendance["members"]
            cards.append(
                (_number(services["count"]), "Dienst" if services["count"] == 1 else "Dienste", "laut Dienstbuch")
            )
            if group["summary"]["recorded"]:
                cards.append((_number(_hours(group)), "Stunden", f"gemeinsame Zeit aller {self.members_label}"))
                cards.append((f"{round(group['summary']['rate'])} %", "Teilnahme", "im Durchschnitt je Dienst"))
        if self.qualifications:
            total = sum(amount for _name, amount in self.qualifications)
            cards.append((_number(total), "Abzeichen", "und Qualifikationen erworben"))
        joined = sum(self.movements[key] for key in JOINS)
        cards.append((_number(joined), "Zugänge", f"im Jahr {self.year}"))
        if self._supervisors():
            cards.append((_number(self._supervisors()), self.staff_label, "begleiten uns"))
        cards.append((_number(sum(self.movements[key] for key in EXITS)), "Abgänge", f"im Jahr {self.year}"))
        cards = cards[:4] if len(cards) >= 4 else cards[:2]

        slide = self._slide(
            f"Unser Jahr {self.year} in Zahlen",
            "Einstieg: ein bis zwei Zahlen herausgreifen und erzählen, was dahintersteckt. Die Stunden zählen jede "
            "anwesende Person einzeln.",
            kicker="Auf einen Blick",
        )
        top, height, gap = design.TOP, design.CONTENT_HEIGHT, design.GAP
        left_width = 4.4
        design.add_figure(
            slide,
            (design.MARGIN, top, left_width, height),
            _number(members),
            self.members_label,
            _versus(members, self.data["previous"]["total"], self.year),
            strong=True,
            size=96,
        )
        rows = (len(cards) + 1) // 2
        left = design.MARGIN + left_width + gap
        for index, (value, label, hint) in enumerate(cards):
            x, width = design.column(index % 2, 2, left=left, width=design.WIDTH - design.MARGIN - left, gap=gap)
            size = (height - gap * (rows - 1)) / rows
            design.add_figure(slide, (x, top + (index // 2) * (size + gap), width, size), value, label, hint, size=54)

    def _changes(self):
        """From last year's members to this year's."""
        before, now = self.data["previous"]["total"], self.data["members"]["total"]
        joined, left = (sum(self.movements[key] for key in keys) for keys in (JOINS, EXITS))
        if not (joined or left):
            return
        if now == before:
            title = f"Stabil geblieben: weiterhin {_count(now, 'Mitglied', 'Mitglieder')}"
        else:
            title = f"Wir sind {'gewachsen' if now > before else 'kleiner geworden'}: {_versus(now, before, self.year)}"
        slide = self._slide(
            title,
            f"Ende {self.year - 1}: {before}, Zugänge: {joined}, Abgänge: {left}, Ende {self.year}: {now}. "
            "Die Gründe der Abgänge stehen bewusst nicht auf der Folie.",
            kicker=self.members_label,
        )
        box = design.add_chart_card(slide, (design.MARGIN, 1.8, 8.45, 4.85), "Mitglieder jeweils am 31.12.")
        description = f"Mitglieder Ende {self.year - 1}: {before}, Ende {self.year}: {now}"
        steps = [(f"Ende {self.year - 1}", "total", before)]
        steps += [(MOVEMENT_LABELS[key], "plus", self.movements[key]) for key in JOINS if self.movements[key]]
        steps += [(MOVEMENT_LABELS[key], "minus", self.movements[key]) for key in EXITS if self.movements[key]]
        steps.append((f"Ende {self.year}", "total", now))
        if before + joined - left == now:
            design.add_waterfall(slide, box, steps, description)
        else:
            # The report itself flags the contradiction; bars that do not add up would mislead the audience.
            design.add_bars(slide, box, [steps[0][0], steps[-1][0]], [before, now], "Mitglieder", description)
        x, width = 9.4, design.WIDTH - design.MARGIN - 9.4
        transferred = self.movements["exit_ea"]
        hint = f"davon {transferred} in die Einsatzabteilung" if transferred else ""
        design.add_figure(slide, (x, 1.8, width, 2.3), f"+{joined}", "Zugänge")
        design.add_figure(slide, (x, 4.35, width, 2.3), f"−{left}" if left else "0", "Abgänge", hint)

    def _years(self):
        history = _history(self.department, self.data)
        if len(history) < MIN_YEARS:
            return
        first_year, first = history[0]
        slide = self._slide(
            f"So haben wir uns seit {first_year} entwickelt",
            f"Von {first} auf {history[-1][1]} Mitglieder. Jeweils zum 31.12., aus den festgeschriebenen "
            "Jahresmeldungen. Jahre ohne festgeschriebene Meldung fehlen.",
            kicker=self.members_label,
        )
        design.add_bars(
            slide,
            design.add_chart_card(
                slide,
                (design.MARGIN, design.TOP, design.WIDTH - 2 * design.MARGIN, design.CONTENT_HEIGHT),
                "Mitglieder jeweils am 31.12.",
            ),
            [str(year) for year, _total in history],
            [total for _year, total in history],
            "Mitglieder",
            "Mitglieder je Jahr: " + ", ".join(f"{year}: {total}" for year, total in history),
            highlight=(len(history) - 1,),
        )

    def _people(self):
        """Ages in total and one share. No ages by gender and no count of „divers“: in a group this
        small, both would point at single young people in front of an audience."""
        rows = self.data["age"]
        filled = [index for index, row in enumerate(rows) if row["total"]]
        if not filled:
            return
        rows = rows[filled[0] : filled[-1] + 1]
        labels = {"lt5": "unter 5", "gt18": "über 18"}
        names = [labels.get(row["key"], row["key"]) for row in rows]
        members = self.data["members"]
        shares = members["total"] >= MIN_MEMBERS_FOR_SHARE and members["w"] > 0
        span = f"{names[0]} bis {names[-1]}" if len(names) > 1 else names[0]
        slide = self._slide(
            f"Unsere Altersspanne: {span} Jahre",
            f"Alter am 31.12.{self.year}. Das Alter ist bewusst nicht nach Geschlecht aufgeteilt, damit niemand "
            "einzeln erkennbar wird. Die genaue Aufteilung steht in der Jahresmeldung.",
            kicker=self.members_label,
        )
        card = (design.MARGIN, 1.8, 8.05 if shares else design.WIDTH - 2 * design.MARGIN, 4.85)
        design.add_bars(
            slide,
            design.add_chart_card(slide, card, f"{self.members_label} je Alter in Jahren"),
            names,
            [row["total"] or None for row in rows],
            "Mitglieder",
            "Mitglieder je Alter: " + ", ".join(f"{n}: {row['total']}" for n, row in zip(names, rows, strict=True)),
        )
        if not shares:
            return
        box = (9.0, 1.8, design.WIDTH - design.MARGIN - 9.0, 4.85)
        design.add_card(slide, box)
        side = 3.3
        share = members["w"] / members["total"]
        design.add_ring(
            slide,
            (box[0] + (box[2] - side) / 2, 2.0, side, side),
            share,
            "weiblich",
            f"{round(share * 100)} Prozent der Mitglieder sind weiblich",
        )
        previous = self.data["previous"]
        if previous["total"] >= MIN_MEMBERS_FOR_SHARE:
            text = f"{self.year - 1} waren es {round(100 * previous['w'] / previous['total'])} %"
            design.add_text(
                slide,
                (box[0] + 0.3, 5.6, box[2] - 0.6, 0.7),
                [(text, 16, design.INK, False)],
                align=design.PP_ALIGN.CENTER,
            )

    def _participation(self):
        if not self.attendance or not self.attendance["members"]["summary"]["recorded"]:
            return
        group, services = self.attendance["members"], self.attendance["services"]
        rate = round(group["summary"]["rate"])
        slide = self._slide(
            f"Im Schnitt waren {rate} % bei den Diensten dabei",
            "Anteil der Anwesenden an allen erfassten Einträgen (anwesend, entschuldigt, gefehlt). Interne Dienste "
            "sind nicht enthalten. Monate ohne Balken: kein Dienst mit erfasster Anwesenheit.",
            kicker="Dienste",
        )
        rates = [None if row["rate"] is None else round(row["rate"]) for row in group["months"]]
        months = [MONTHS[int(row["month"][-2:]) - 1] for row in group["months"]]
        known = [value for value in rates if value is not None]
        best = [index for index, value in enumerate(rates) if value == max(known)] if len(known) > 1 else []
        caption = "Teilnahme je Monat, dunkel der beste Monat" if best else "Teilnahme je Monat"
        design.add_bars(
            slide,
            design.add_chart_card(slide, (design.MARGIN, 1.8, 8.75, 4.85), caption),
            months,
            rates,
            "Teilnahme",
            "Teilnahme je Monat: "
            + ", ".join(f"{month} {value} %" for month, value in zip(months, rates, strict=True) if value is not None),
            number_format='0" %"',
            highlight=best,
        )
        held = [row["present"] for row in group["services"] if row["recorded"]]
        facts = [
            (_decimal(sum(held) / len(held)), "Anwesende je Dienst"),
            (_decimal(services["hours"]), "Stunden Programm"),
        ]
        before = self.previous_attendance and self.previous_attendance["members"]["summary"]
        if before and before["recorded"]:
            facts.append((f"{round(before['rate'])} %", f"Teilnahme {self.year - 1}"))
        x, width, gap = 9.7, design.WIDTH - design.MARGIN - 9.7, design.GAP
        height = (4.85 - gap * (len(facts) - 1)) / len(facts)
        for index, (value, label) in enumerate(facts):
            design.add_figure(slide, (x, 1.8 + index * (height + gap), width, height), value, label, size=40)

    def _highlights(self):
        """Best attended services as a start; photos are the user's part."""
        best = []
        if self.attendance:
            services = zip(self.attendance["services"]["items"], self.attendance["members"]["services"], strict=True)
            ranked = sorted(services, key=lambda row: -row[1]["present"])
            for service, counts in ranked:
                if counts["present"] and service["topic"] and service["topic"] not in {row[0] for row in best}:
                    best.append((service["topic"], service["start"][:10], counts["present"]))
        slide = self._slide(
            "Unsere Höhepunkte",
            "Fotos einfügen: auf das Symbol in der Fläche klicken. Vorgeschlagen sind die am besten besuchten Dienste, "
            "die Texte lassen sich überschreiben. Vor dem Zeigen prüfen, ob für alle Abgebildeten eine "
            "Fotoeinwilligung vorliegt.",
            design.PHOTO_LAYOUT,
            kicker="Dienste",
        )
        for number, (topic, day, present) in zip(design.CAPTIONS, best[:3], strict=False):
            frame = slide.placeholders[number].text_frame
            frame.text = topic if len(topic) <= 60 else f"{topic[:58].rstrip()} …"
            frame.paragraphs[0].runs[0].font.bold = True
            detail = frame.add_paragraph().add_run()
            detail.text = f"{date.fromisoformat(day):%d.%m.%Y} · {present} dabei"
            detail.font.size = design.Pt(16)
            detail.font.color.theme_color = design.MUTED

    def _achievements(self):
        if not self.qualifications:
            return
        total = sum(amount for _name, amount in self.qualifications)
        shown = self.qualifications[:MAX_QUALIFICATIONS]
        rest = total - sum(amount for _name, amount in shown)
        rows = [*shown, ("Weitere", rest)] if rest else shown
        slide = self._slide(
            f"{_count(total, 'Abzeichen oder Qualifikation', 'Abzeichen und Qualifikationen')} erworben",
            f"Gezählt sind Qualifikationen mit Erwerbsdatum in {self.year} von Mitgliedern, die heute zur Abteilung "
            "gehören. Ein guter Moment, um den Jugendlichen zu gratulieren.",
            kicker="Ausbildung",
        )
        card = (design.MARGIN, 1.8, 7.9, 4.85)
        design.add_illustration(slide, "ausbildung", 8.75, 2.55, 4.1)
        design.add_bars(
            slide,
            design.add_chart_card(slide, card),
            [name if len(name) <= 32 else f"{name[:30].rstrip()} …" for name, _amount in rows],
            [amount for _name, amount in rows],
            "Erworben",
            "Erworben: " + ", ".join(f"{name}: {amount}" for name, amount in rows),
            horizontal=True,
        )

    def _activities(self):
        manual = (self.data.get("manual") or {}).get("activities") or []
        rows = [row for row in manual if row.get("label") and row.get("value")][:MAX_ACTIVITIES]
        if not rows:
            return
        slide = self._slide(
            "Das haben wir außerdem geschafft",
            "Die Werte stammen aus der Jahresmeldung, Bereich „Aktivitäten Anzahl“. Dort lassen sie sich ergänzen.",
            kicker="Aktivitäten",
        )
        per_row = len(rows) if len(rows) <= 3 else (len(rows) + 1) // 2
        lines, gap = -(-len(rows) // per_row), design.GAP
        height = (4.85 - gap * (lines - 1)) / lines
        for index, row in enumerate(rows):
            x, width = design.column(index % per_row, per_row, gap=gap)
            box = (x, 1.8 + (index // per_row) * (height + gap), width, height)
            design.add_figure(slide, box, _number(row["value"]), row["label"], size=66 if lines == 1 else 48)

    def _outlook(self):
        slide = self._slide(
            f"Das haben wir {self.year + 1} vor",
            "Stichpunkte in die drei Felder schreiben. Leere Felder zeigen in der Präsentation keinen Hinweistext.",
            design.OUTLOOK_LAYOUT,
            kicker="Ausblick",
        )
        design.add_illustration(slide, "orientierung", 0.45, 2.6, 4.2)
        for index, heading in enumerate(("Termine", "Ziele", "Wünsche")):
            x, y, _width, height = design.outlook_row(index)
            design.add_badge(slide, (x + 0.35, y + height / 2 - 0.35, 0.7, 0.7), str(index + 1))
            design.add_text(
                slide,
                (x + 1.25, y + height / 2 - 0.35, 1.6, 0.7),
                [(heading, 24, design.INK, True)],
                anchor=design.MSO_ANCHOR.MIDDLE,
                name=heading,
            )

    def _thanks(self):
        slide = self._slide(
            "Danke!",
            "Zeit für Dank an alle, die mitgeholfen haben, und für Fragen.",
            design.CLOSING_LAYOUT,
        )
        design.add_illustration(slide, "verein", 7.1, 1.35, 6.0)
        text = f"An alle {self.members_label}, {self.staff_label}, Eltern und Unterstützer."
        team = self.attendance and self.attendance["staff"]
        if team and _hours(team):
            text += (
                f"\n{_count(_hours(team), 'Stunde', 'Stunden')} haben {self.staff_label} bei den Diensten geleistet."
            )
        design.fill(slide, design.SUBTITLE, text)


def build_slides(department, data, *, services=None, with_qualifications=False, logo=None):
    """The finished file. ``services``: the services whose attendance the caller may see, else ``None``.
    ``logo``: PNG data."""
    year = data["year"]
    own = None if services is None else services.filter(department=department)
    return _Deck(
        department,
        data,
        None if own is None else _attendance(own, year),
        None if own is None else _attendance(own, year - 1),
        _qualifications(department, year) if with_qualifications else [],
        logo,
    ).build()
