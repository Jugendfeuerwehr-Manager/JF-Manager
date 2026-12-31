"""Fictitious protective clothing for ``seed_demo --feuerwehr``: personal issue, spares, sets, inspections, laundry.

Uses no random numbers, so the rest of the demo data stays the same and every case below is always there.
"""

from datetime import timedelta

GROUP = "KLD"
STORE = "Kleiderkammer Einsatz"
SET_NAME = "Loop-System"

# (Artikel, Typ, Hersteller, Kategorie, höchstens Wäschen, Aussonderung nach Jahren, erste Nummer, Größen)
ARTICLES = (
    ("Einsatzjacke", "Modell A", "Muster Schutzkleidung", "Oberbekleidung", 25, 10, 1000, ("48", "50", "52", "54")),
    ("Einsatzhose", "Modell A", "Muster Schutzkleidung", "Oberbekleidung", 25, 10, 1100, ("48", "50", "52", "54")),
    ("Feuerwehrhelm", "Modell H", "Beispiel Helme", "Kopfschutz", None, 15, 1200, ("52-64",)),
    ("Einsatzhandschuhe", "Modell F", "Muster Schutzkleidung", "Handschutz", None, None, 1300, ("8", "9", "10", "11")),
    ("Feuerwehrstiefel", "Modell S", "Beispiel Schuhe", "Fußschutz", None, None, 1400, ("40", "42", "44", "46")),
)
# Bestandteile eines Loop-Systems: immer zusammen ausgegeben und geprüft
LOOP_PARTS = (("Rettungsschlaufe", 1500), ("HMS-Karabiner", 1600), ("BSK-Karabiner", 1700))
# (Kurzname, Bezeichnung, Art, Prüfpunkte, geeignet für)
INSPECTION_TYPES = (
    (
        "SPK",
        "Sichtprüfung Schutzkleidung",
        "inspection",
        ("Obermaterial und Nähte ohne Schaden", "Reflexstreifen vollständig", "Verschlüsse gängig"),
        ("Einsatzjacke", "Einsatzhose"),
    ),
    (
        "HLM",
        "Helmprüfung",
        "inspection",
        ("Helmschale ohne Risse", "Innenausstattung und Kinnriemen in Ordnung", "Visier klar"),
        ("Feuerwehrhelm",),
    ),
    (
        "LOOP",
        "Jahresprüfung Loop-System",
        "inspection",
        ("Band und Nähte ohne Schaden", "Karabiner schließt und verriegelt"),
        tuple(name for name, _number in LOOP_PARTS),
    ),
    ("WA", "Wäsche und Imprägnierung", "cleaning", (), ("Einsatzjacke", "Einsatzhose")),
)
CHECKED_BY = {"Einsatzjacke": "SPK", "Einsatzhose": "SPK", "Feuerwehrhelm": "HLM"}
SPARES = {"Einsatzjacke": 4, "Einsatzhose": 4, "Feuerwehrhelm": 2, "Einsatzhandschuhe": 3}
# Tage bis zur nächsten Prüfung, reihum: überfällig, bald fällig und später
DUE_DAYS = (-9, 5, 18, 64, 120, 150, 190, 220, 250, 280, 300, 330)
WASHES = (6, 11, 23, 3, 14, 8, 17, 5, 9, 12, 2, 7)
LOOP_SETS = 8  # so viele der Personen tragen Atemschutz
LOOP_SPARES = 2


class ClothingSeeder:
    def __init__(self, today, department, people, keeper):
        self.today, self.department, self.people, self.keeper = today, department, people, keeper
        self.pieces = []

    def run(self):
        self._master_data()
        self._personal_issue()
        self._spares()
        self._loop_sets()
        self._recompute()  # die Aufträge richten sich nach den Fälligkeiten
        self._orders()
        return self.pieces

    def _day(self, offset):
        return self.today + timedelta(days=offset)

    def _master_data(self):
        from equipment.models import Article, EquipmentGroup, InspectionType
        from inventory.models import StorageLocation

        StorageLocation.objects.get_or_create(name=STORE, department=self.department)
        self.group = EquipmentGroup.objects.get(code=GROUP)
        self.articles = {
            name: Article.objects.create(
                group=self.group,
                name=name,
                model=model,
                manufacturer=manufacturer,
                category=category,
                max_washes=max_washes,
                retire_after_years=years,
            )
            for name, model, manufacturer, category, max_washes, years, _number, _sizes in ARTICLES
        }
        for name, _number in LOOP_PARTS:
            self.articles[name] = Article.objects.create(
                group=self.group, name=name, manufacturer="Beispiel Seiltechnik", category=SET_NAME
            )
        self.types = {}
        for code, name, kind, points, articles in INSPECTION_TYPES:
            yearly = {"interval_value": 1, "interval_unit": "year"} if kind == "inspection" else {}
            checklist = [
                {"position": index, "label": label, "kind": "boolean"} for index, label in enumerate(points, start=1)
            ]
            self.types[code] = InspectionType.objects.create(
                group=self.group, code=code, name=name, kind=kind, checklist=checklist, **yearly
            )
            self.types[code].articles.set([self.articles[article] for article in articles])

    def _piece(self, article, number, member=None, **extra):
        from equipment.models import Article, Asset

        article = self.articles[article]
        shared = {field: getattr(article, field) for field in Article.SHARED_FIELDS}
        in_service = self._day(-400 - 365 * (number % 7))
        piece = Asset.objects.create(
            group=self.group,
            article=article,
            department=self.department,
            number=str(number),
            barcode=f"{GROUP}{number}",
            member=member,
            assigned_since=in_service + timedelta(days=14) if member else None,
            location="" if member else STORE,
            built_year=in_service.year,
            in_service_since=in_service,
            **shared,
            **extra,
        )
        self.pieces.append(piece)
        return piece

    def _record(self, piece, code, date, valid_until=None):
        from equipment.models import AssetInspection

        kind = self.types[code]
        AssetInspection.objects.create(
            asset=piece,
            type=kind,
            kind=kind.kind,
            code=code,
            title=kind.name,
            date=date,
            result="passed",
            valid_until=valid_until,
            performed_by="Deniz Kaya",
        )

    def _inspected(self, piece, code, due_in):
        self._record(piece, code, self._day(due_in - 365), self._day(due_in))

    def _article_piece(self, row, index, member=None):
        name, *_rest, max_washes, _years, first_number, sizes = row
        washes = WASHES[index % len(WASHES)] if max_washes else None
        piece = self._piece(name, first_number + index + 1, member, size=sizes[index % len(sizes)], wash_count=washes)
        if name in CHECKED_BY:
            self._inspected(piece, CHECKED_BY[name], DUE_DAYS[(index + first_number // 100) % len(DUE_DAYS)])
        if washes:
            self._record(piece, "WA", self._day(-30 - index * 9))
        return piece

    def _personal_issue(self):
        self.issued = {
            row[0]: [self._article_piece(row, index, member) for index, member in enumerate(self.people)]
            for row in ARTICLES
        }

    def _spares(self):
        self.spares = {
            row[0]: [self._article_piece(row, len(self.people) + index) for index in range(SPARES.get(row[0], 0))]
            for row in ARTICLES
        }

    def _loop_sets(self):
        from equipment.models import AssetSet

        for index in range(LOOP_SETS + LOOP_SPARES):
            member = self.people[index] if index < LOOP_SETS else None
            label = f"{SET_NAME} {index + 1:02d}"
            bundle = AssetSet.objects.create(name=label, barcode=f"SET-LOOP-{index + 1:02d}")
            for name, first_number in LOOP_PARTS:
                piece = self._piece(name, first_number + index + 1, member, bundle=bundle)
                self._inspected(piece, "LOOP", DUE_DAYS[(index + 1) % len(DUE_DAYS)])

    def _recompute(self):
        from equipment.services import recompute

        recompute([piece.pk for piece in self.pieces])

    def _orders(self):
        """Kleiderkammer: fällige Prüfungen, ein Rücklauf in der Wäsche, ein Mangel und ein ausgewaschenes Stück."""
        from equipment.workshops import move, open_order, report_defect, sync_due, workshop_for

        returned, worn_out = self.spares["Einsatzjacke"][:2]
        workshop = workshop_for(returned)
        sync_due(workshop)
        order = open_order(returned, title="Verschmutzt nach Küchenbrand", source="return", user=self.keeper)
        laundry = workshop.stations.filter(asset_status="workshop").first()
        if laundry:
            move(order, laundry, user=self.keeper)
        report_defect(self.issued["Einsatzhose"][3], "Reflexstreifen am Knie löst sich", self.keeper)
        worn_out.wash_count = worn_out.max_washes  # erscheint in der Übersicht unter „Aussondern“
        worn_out.save(update_fields=["wash_count"])
