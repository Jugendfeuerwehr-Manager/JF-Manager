"""Fictitious fire brigade data for ``seed_demo --feuerwehr``: departments, crew, vehicles, workshops and operations.

Switches the preview modules on, because they ship switched off. Everything is invented; plates use the unassigned
district code "XX".
"""

from datetime import datetime, time, timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone
from dynamic_preferences.registries import global_preferences_registry

from settings_manager.modules import MODULES, SECTION

DEPARTMENTS = (
    ("einsatz-mitte", "Einsatzabteilung Musterstadt-Mitte", "#7f1d1d"),
    ("einsatz-nord", "Einsatzabteilung Musterstadt-Nord", "#1e3a8a"),
)
# (Konto, Vorname, Nachname, Rollen); die Person ist zugleich Mitglied der Einsatzabteilung Mitte
ACCOUNTS = (
    ("einsatzleitung", "Jonas", "Brandt", ("operation_leader", "qualification_manager")),
    ("funkzentrale", "Nora", "Beck", ("operation_control",)),
    ("fahrzeugfuehrung", "Miriam", "Koch", ("vehicle_leader",)),
    ("atemschutzwart", "Deniz", "Kaya", ("equipment_keeper",)),
    ("zugfuehrung", "Rolf", "Ahrens", ("platoon_leader", "accident_manager")),
)
CREW = {
    "einsatz-mitte": (
        ("Tobias", "Frey"),
        ("Sara", "Lindner"),
        ("Paul", "Hartwig"),
        ("Lena", "Vogt"),
        ("Jan", "Weber"),
        ("Aylin", "Demir"),
        ("Karl", "Osterloh"),
        ("Pia", "Reuter"),
        ("Sven", "Maurer"),
        ("Hanna", "Zeller"),
        ("Timo", "Krause"),
        ("Olga", "Petrov"),
    ),
    "einsatz-nord": (("Nele", "Brandis"), ("Emre", "Aksoy"), ("Mats", "Holm"), ("Ute", "Seibold"), ("Rico", "Lang")),
}

WITHOUT_EMAIL = ("Zeller", "Petrov")


def _boolean(position, label):
    return {"position": position, "label": label, "kind": "boolean"}


def _numeric(position, label, unit, low, high):
    row = {"position": position, "label": label, "kind": "numeric", "unit": unit, "min": low, "max": high}
    return {**row, "decimals": 1}


# (Gruppe, Kurzname, Bezeichnung, Intervall, Einheit, Prüfpunkte)
INSPECTION_TYPES = (
    (
        "GAS",
        "DP",
        "Sicht-, Dicht- und Funktionsprüfung",
        6,
        "month",
        [_boolean(1, "Sichtprüfung ohne Befund"), _numeric(2, "Dichtprüfung nach 1 min", "mbar", 0, 1)],
    ),
    (
        "GAS",
        "PAJ",
        "Jahresprüfung",
        1,
        "year",
        [_boolean(1, "Sichtprüfung ohne Befund"), _numeric(2, "Mitteldruck", "bar", 6, 9)],
    ),
    ("GSO", "ELT", "Elektroprüfung", 1, "year", [_boolean(1, "Sichtprüfung ohne Befund")]),
    ("SLH", "SDR", "Druckprüfung", 1, "year", [_boolean(1, "Druck gehalten")]),
    ("FZG", "HU", "Hauptuntersuchung", 1, "year", []),
)
# (Name, Kürzel, Gültigkeit in Monaten oder None, weitere Angaben)
QUALIFICATIONS = (
    ("Atemschutzgeräteträger", "AGT", None, {"category": "course", "for_respiratory": True}),
    ("Belastungsübung Atemschutz", "BÜ", 12, {"needs_document": False, "for_respiratory": True}),
    ("Unterweisung Atemschutz", "UW-A", 12, {"needs_document": False, "for_respiratory": True}),
    ("Eignung Atemschutz (G26.3)", "G26.3", 36, {"category": "exam", "is_medical": True, "for_respiratory": True}),
    ("Maschinist", "MA", None, {"category": "course"}),
    ("Truppführer", "TF", None, {"category": "course"}),
    ("Gruppenführer", "GF", None, {"category": "course"}),
    ("Führerschein Klasse C", "FS-C", 60, {"licence_classes": "C, C1"}),
)
# Funktion, Bedarf, nötige Nachweise (Kürzel)
DEMAND = (
    ("Atemschutz", 8, ("AGT", "BÜ", "UW-A", "G26.3")),
    ("Maschinist", 3, ("MA", "FS-C")),
    ("Truppführung", 5, ("TF",)),
    ("Gruppenführung", 2, ("GF",)),
)
GROUPS = (
    ("FZG", "Fahrzeuge", "vehicle"),
    ("GAS", "Atemschutz", "device"),
    ("KLD", "Einsatzkleidung", "psa"),
    ("GSO", "Sonstige Geräte", "device"),
    ("SLH", "Schläuche", "device"),
)
WORKSHOPS = (
    (
        "Atemschutzwerkstatt",
        "pi pi-shield",
        ("GAS",),
        (("Annahme", 30, "", False), ("Prüfen", None, "workshop", False), ("Fertig", None, "ready", True)),
    ),
    (
        "Gerätewart",
        "pi pi-wrench",
        ("GSO", "SLH"),
        (("Geplant", 30, "", False), ("In Arbeit", None, "workshop", False), ("Fertig", None, "ready", True)),
    ),
    (
        "KFZ",
        "pi pi-truck",
        ("FZG",),
        (("Geplant", 60, "", False), ("In Arbeit", None, "workshop", False), ("Fertig", None, "ready", True)),
    ),
)


class BrigadeSeeder:
    def __init__(self, today, rng, admin, password, email_domain):
        self.today, self.rng, self.admin = today, rng, admin
        self.password, self.email_domain = password, email_domain
        self.accounts = {}

    def run(self):
        self._modules()
        self._departments()
        self._people()
        self._equipment()
        self._workshops()
        self._clothing()
        self._operations()
        self._qualifications()
        self._training()
        self._accident()
        self._briefings()
        self._contacts()
        return self.accounts

    def _day(self, offset):
        return self.today + timedelta(days=offset)

    def _at(self, day, hour, minute=0):
        return timezone.make_aware(datetime.combine(day, time(hour, minute)))

    def _modules(self):
        preferences = global_preferences_registry.manager()
        for module in MODULES:
            if module.preview and module.key != "mpf":  # der Abgleich braucht einen echten Connector
                preferences[f"{SECTION}__{module.key}"] = True

    def _departments(self):
        from departments.models import Department

        self.departments = {
            code: Department.objects.create(
                name=name,
                code=code,
                color=color,
                kind=Department.Kind.EINSATZ,
                address="Am Feuerwehrhaus 1, 12345 Musterstadt",
                description="Fiktive Abteilung für Demonstrationen.",
            )
            for code, name, color in DEPARTMENTS
        }
        self.mitte = self.departments["einsatz-mitte"]

    def _member(self, first, last, department):
        from members.models import Member, Status

        member = Member.objects.create(
            name=first,
            lastname=last,
            birthday=self.today.replace(day=1, year=self.today.year - self.rng.randint(21, 55)),
            joined=self._day(-self.rng.randint(400, 9000)),
            status=Status.objects.get(name="Aktiv"),
            # Einige ohne Adresse, wie im echten Bestand
            email="" if last in WITHOUT_EMAIL else f"mitglied{Member.objects.count()}@{self.email_domain}",
        )
        member.departments.add(department)
        return member

    def _people(self):
        from departments.assignment_sources import set_local_groups
        from departments.models import RoleTemplate, UserDepartmentRole
        from portal.models import AccountLink

        self.crew = {}
        for username, first, last, roles in ACCOUNTS:
            user = get_user_model().objects.create_user(
                username=username,
                password=self.password,
                first_name=first,
                last_name=last,
                email=f"{username}@{self.email_domain}",
            )
            user.favorite_department = self.mitte
            user.save(update_fields=["favorite_department"])
            UserDepartmentRole.objects.create(user=user, department=self.mitte)
            set_local_groups(user, self.mitte.pk, [RoleTemplate.objects.get(key=key).group for key in roles])
            member = self._member(first, last, self.mitte)
            AccountLink.objects.create(
                user=user, member=member, linked_by=self.admin, status=AccountLink.Status.CONFIRMED
            )
            self.accounts[username] = user
            self.crew[username] = member
        self.members = {
            code: [self._member(first, last, self.departments[code]) for first, last in names]
            for code, names in CREW.items()
        }

    # --- Geräte und Werkstätten ---------------------------------------------------------------------------

    def _equipment(self):
        from equipment.models import Asset, EquipmentGroup, InspectionType
        from equipment.services import recompute

        self.groups = {
            code: EquipmentGroup.objects.get_or_create(
                code=code, defaults={"name": name, "kind": kind, "sort_order": index}
            )[0]
            for index, (code, name, kind) in enumerate(GROUPS)
        }
        self.types = {
            code: InspectionType.objects.get_or_create(
                group=self.groups[group],
                code=code,
                defaults={"name": name, "interval_value": value, "interval_unit": unit, "checklist": checklist},
            )[0]
            for group, code, name, value, unit, checklist in INSPECTION_TYPES
        }
        self.vehicles = [
            Asset.objects.create(
                group=self.groups["FZG"],
                department=self.mitte,
                name=name,
                number=str(index + 1),
                plate=f"XX-FW 12{index + 1:02d}",
                location="Fahrzeughalle",
                details={"crew": crew, "licence": "C"},
            )
            for index, (name, crew) in enumerate((("HLF 20", 9), ("LF 10", 9), ("DLK 23", 3)))
        ]
        self.assets = []
        self._load_vehicles()
        for index, vehicle in enumerate(self.vehicles):
            self._inspected(vehicle, "HU", self._day((23, 75, 160)[index]))
        recompute([asset.pk for asset in [*self.assets, *self.vehicles]])

    def _asset(self, group, name, number, vehicle=None, compartment="", *, article=None, **extra):
        from equipment.models import Article, Asset

        if article:  # gleiche Stücke bilden später ein Arbeitspaket
            article = Article.objects.get_or_create(group=self.groups[group], name=article)[0]
        asset = Asset.objects.create(
            group=self.groups[group],
            article=article,
            department=self.mitte,
            name=name,
            number=number,
            barcode=f"{group}{number}",
            vehicle=vehicle,
            compartment=compartment,
            location="" if vehicle else "Gerätehaus Mitte",
            **extra,
        )
        self.assets.append(asset)
        return asset

    def _inspected(self, asset, code, due):
        from equipment.models import AssetInspection

        kind = self.types[code]
        days = {"month": 30, "year": 365}[kind.interval_unit] * kind.interval_value
        AssetInspection.objects.create(
            asset=asset,
            type=kind,
            code=code,
            title=kind.name,
            date=due - timedelta(days=days),
            result="passed",
            valid_until=due,
            performed_by="Deniz Kaya",
        )

    def _load_vehicles(self):
        from equipment.models import AssetSet

        rand = self.rng.randint
        for index in range(1, 13):
            vehicle = self.vehicles[index % 2] if index < 9 else None
            place = "Mannschaftsraum" if vehicle else ""
            mask = self._asset("GAS", f"Maske {index:02d}", f"{100 + index}", vehicle, place, article="Atemschutzmaske")
            self._inspected(mask, "DP", self._day(rand(-15, 80)))
            if index < 9:
                apparatus = self._asset(
                    "GAS", f"PA {index:02d}", f"{200 + index}", vehicle, place, article="Pressluftatmer"
                )
                self._inspected(apparatus, "PAJ", self._day(rand(-10, 200)))
        gear = (
            ("Motorsäge", "G1"),
            ("Drucklüfter", "G4"),
            ("Tauchpumpe TP 4/1", "G2"),
            ("Stromerzeuger", "G2"),
            ("Wärmebildkamera", "Mannschaftsraum"),
            ("Halligan-Tool", "G3"),
        )
        for index, (name, place) in enumerate(gear):
            for number, vehicle in enumerate(self.vehicles[:2]):
                asset = self._asset("GSO", name, f"{400 + index * 10 + number}", vehicle, place)
                self._inspected(asset, "ELT", self._day(rand(-5, 250)))
        for index in range(1, 17):
            asset = self._asset(
                "SLH", f"B-Schlauch {index:02d}", f"{500 + index}", self.vehicles[index % 2], "G5", article="B-Schlauch"
            )
            self._inspected(asset, "SDR", self._day(rand(10, 300)))
        self.cylinders = [
            self._asset("GAS", f"Atemluftflasche {index:02d}", f"{300 + index}", article="Atemluftflasche")
            for index in range(1, 7)
        ]

        spare = {asset.name: asset for asset in self.assets}
        bundle = AssetSet.objects.create(name="Atemschutz-Set Reserve", barcode="SET-RESERVE-1")
        for name in ("Maske 12", "Atemluftflasche 01"):
            spare[name].bundle = bundle
            spare[name].save(update_fields=["bundle"])

    def _workshops(self):
        from equipment.models import Workshop, WorkshopStation
        from equipment.workshops import open_order, recall, record_fills, report_defect, report_missing, sync_due

        for order, (name, icon, groups, stations) in enumerate(WORKSHOPS):
            workshop, created = Workshop.objects.get_or_create(
                name=name, defaults={"icon": icon, "sort_order": (order + 1) * 10}
            )
            workshop.groups.set([self.groups[code] for code in groups])
            for index, (station, due_days, status, done) in enumerate(stations if created else ()):
                WorkshopStation.objects.create(
                    workshop=workshop,
                    name=station,
                    sort_order=(index + 1) * 10,
                    auto_due_days=due_days,
                    asset_status=status,
                    is_done=done,
                )
            sync_due(workshop)
        fan = next(asset for asset in self.assets if asset.name == "Drucklüfter")
        keeper = self.accounts["atemschutzwart"]
        report_defect(fan, "Seilzugstarter klemmt", keeper)
        by_number = {asset.number: asset for asset in self.assets}
        report_defect(by_number["102"], "Kopfspinne gerissen", keeper)  # Masken 109 bis 112 liegen als Ersatz bereit
        report_missing(self.vehicles[1], by_number["451"], keeper)
        recall([by_number["205"], by_number["206"]], "Rückruf Lungenautomat, Baujahr 2019", keeper)
        record_fills(self.cylinders[:4], keeper, pressure=300, filled_at=self._at(self._day(-3), 19))
        for asset in self.cylinders[4:]:
            open_order(asset, title="Leere Flaschen aus der Übung", source="return", user=keeper)

    def _clothing(self):
        from departments.demo_clothing import ClothingSeeder

        # Zuerst dieselben Personen wie beim Atemschutz (_qualifications), dann die übrigen Konten
        people = [self.crew["atemschutzwart"], self.crew["fahrzeugfuehrung"], *self.members["einsatz-mitte"][:7]]
        people += [self.crew[name] for name in ("einsatzleitung", "zugfuehrung", "funkzentrale")]
        ClothingSeeder(self.today, self.mitte, people, self.accounts["atemschutzwart"]).run()

    # --- Einsätze -----------------------------------------------------------------------------------------

    def _operations(self):
        from operations import reports

        reports.install_defaults(None, self.admin)
        self._seat_plans()
        self._finished("B 2 Küchenbrand", "Brand", "Wiesengrund 4", 12, (19, 5), with_respiratory=True)
        self._finished("TH 1 Ölspur", "Technische Hilfe", "Mühlweg", 40, (16, 20))
        self._finished("BMA Seniorenheim", "Fehlalarm", "Kirchplatz 2", 75, (3, 10))
        self._finished("BSW Theater", "Brandsicherheitswache", "Kirchplatz 9", 90, (18, 30))
        self._finished("Unwetter Keller", "Unwetter", "Brunnenstraße 31", 130, (21, 45))
        self._running()

    def _seat_plans(self):
        from operations.models import SeatPlan, SeatPlanAssignment
        from operations.seats import PRESETS

        seats = {preset["key"]: preset["seats"] for preset in PRESETS}
        for name, key, vehicle in (("Löschgruppenfahrzeug", "gruppe", 0), ("Drehleiter", "trupp", 2)):
            plan = SeatPlan.objects.create(name=name, seats=seats[key], department=self.mitte)
            SeatPlanAssignment.objects.create(vehicle=self.vehicles[vehicle], plan=plan)

    def _operation(self, keyword, kind, street, alarm_at):
        from operations.models import Operation

        leader = self.crew["einsatzleitung"]
        return Operation.objects.create(
            department=self.mitte,
            keyword=keyword,
            kind=kind,
            street=street,
            postal_code="12345",
            city="Musterstadt",
            alarm_at=alarm_at,
            leader_member=leader,
            leader=f"{leader.name} {leader.lastname}",
            created_by=self.accounts["funkzentrale"],
        )

    def _vehicle(self, operation, vehicle, people, *, minutes=90):
        """Fahrzeug mit Besatzung und Zeiten; Plätze in der Reihenfolge des Sitzplans."""
        from operations.models import OperationPerson, OperationVehicle
        from operations.seats import seats_for

        start = operation.alarm_at + timedelta(minutes=5)
        line = OperationVehicle.objects.create(
            operation=operation,
            vehicle=vehicle,
            departed_at=start,
            arrived_at=start + timedelta(minutes=6),
            left_at=start + timedelta(minutes=minutes - 8),
            returned_at=start + timedelta(minutes=minutes),
            kilometres=self.rng.randint(3, 14),
        )
        for seat, member in zip(seats_for(vehicle), people, strict=False):
            OperationPerson.objects.create(
                operation=operation,
                member=member,
                vehicle=vehicle,
                place=OperationPerson.Place.VEHICLE,
                seat=seat["key"],
                seat_label=seat["label"],
                task=seat["label"][:30],
            )
        return line

    def _submit(self, line, answers, user):
        from operations import access, reports
        from operations.models import ReportKind

        operation = line.operation
        report = reports.ensure_report(operation, ReportKind.VEHICLE, user, vehicle=line)
        members = set(access.crew_candidates(operation, all_departments=True).values_list("pk", flat=True))
        usable = access.usable_assets(self.admin, operation)
        report = reports.save_vehicle_report(report, {"answers": answers}, user, members=members, usable=usable)
        reports.submit_vehicle_report(report, user)

    def _respiratory(self, operation, vehicle, *, confirmed):
        from equipment.models import Asset

        users = operation.people.filter(vehicle=vehicle, seat__startswith="attack")
        load = list(Asset.objects.filter(vehicle=vehicle, group__code="GAS").order_by("name"))
        masks = [asset for asset in load if asset.name.startswith("Maske")]
        devices = [asset for asset in load if asset.name.startswith("PA")]
        for person, mask, device in zip(users, masks, devices, strict=False):
            person.respiratory = True
            person.mask, person.breathing_apparatus = mask, device
            person.pressure_start, person.pressure_end = 300, self.rng.randint(8, 14) * 10
            person.respiratory_minutes = self.rng.randint(18, 27)
            if confirmed:
                person.confirmed_at, person.confirmed_by = timezone.now(), self.accounts["einsatzleitung"]
            person.save()

    def _finished(self, keyword, kind, street, days_ago, at, *, with_respiratory=False):
        from operations import reports, services
        from operations.models import Operation, ReportKind

        leader = self.accounts["einsatzleitung"]
        operation = self._operation(keyword, kind, street, self._at(self._day(-days_ago), *at))
        people = [self.crew["atemschutzwart"], self.crew["fahrzeugfuehrung"], *self.members["einsatz-mitte"][:4]]
        line = self._vehicle(operation, self.vehicles[0], people)
        if with_respiratory:
            self._respiratory(operation, self.vehicles[0], confirmed=True)
        self._submit(line, {"aufgabe": ["Bereitstellung"]}, self.accounts["fahrzeugfuehrung"])
        operation.ended_at = line.returned_at
        operation.save(update_fields=["ended_at"])
        operation = Operation.objects.get(pk=operation.pk)
        report = reports.ensure_report(operation, ReportKind.TOTAL, leader)
        reports.save_total_report(report, {"text": reports.suggest_text(operation, report)}, leader)
        services.finalize(Operation.objects.get(pk=operation.pk), leader)

    def _running(self):
        """Ein laufender Einsatz: ein Fahrzeugbericht liegt vor, einer ist in Arbeit, einer fehlt."""
        from operations.models import DiaryEntry, OperationPerson, OperationUnit

        alarm = timezone.now().replace(second=0, microsecond=0) - timedelta(minutes=70)
        operation = self._operation("B 3 Zimmerbrand", "Brand", "Lindenweg 14", alarm)
        crew = self.members["einsatz-mitte"]
        first = self._vehicle(
            operation, self.vehicles[0], [crew[4], self.crew["fahrzeugfuehrung"], crew[0], *crew[1:4]], minutes=60
        )
        self._respiratory(operation, self.vehicles[0], confirmed=False)
        answers = {"aufgabe": ["Menschenrettung", "Brandbekämpfung"], "loeschmittel": ["Wasser"], "wasser": 600}
        self._submit(first, answers, self.accounts["fahrzeugfuehrung"])
        self._vehicle(operation, self.vehicles[1], crew[5:9], minutes=60)
        self._vehicle(operation, self.vehicles[2], crew[9:11], minutes=60)
        OperationPerson.objects.create(
            operation=operation, member=self.crew["funkzentrale"], place=OperationPerson.Place.CONTROL
        )
        OperationUnit.objects.create(operation=operation, name="Rettungsdienst Musterkreis", leaders=1, crew=3)
        for minutes, message in ((6, "HLF 20 an Einsatzstelle, Rauch aus Fenster 1. OG"), (31, "Feuer aus")):
            DiaryEntry.objects.create(
                operation=operation,
                at=alarm + timedelta(minutes=minutes),
                sender="HLF 20",
                message=message,
                created_by=self.accounts["funkzentrale"],
            )

    # --- Personal ----------------------------------------------------------------------------------------

    def _give(self, member, code, *, left=None, ago=900):
        """``left``: Tage bis zum Ablauf (negativ = abgelaufen); ohne Angabe läuft der Nachweis nicht ab."""
        from qualifications.models import Qualification

        kind = self.qualifications[code]
        until = None if left is None else self._day(left)
        start = self._day(-ago) if until is None else until - timedelta(days=30 * kind.validity_period)
        return Qualification.objects.create(
            type=kind,
            member=member,
            date_acquired=start,
            date_expires=until,
            issued_by="Kreisfeuerwehrverband Musterkreis",
        )

    def _qualifications(self):
        """Atemschutz liegt mit Absicht unter dem Bedarf: abgelaufene, bald ablaufende und fehlende Nachweise."""
        from qualifications.models import FunctionRequirement, QualificationType

        self.qualifications = {
            code: QualificationType.objects.create(
                name=name, short_name=code, expires=months is not None, validity_period=months, **extra
            )
            for name, code, months, extra in QUALIFICATIONS
        }
        self.qualifications["GF"].includes.add(self.qualifications["TF"])
        for order, (name, needed, codes) in enumerate(DEMAND):
            function = FunctionRequirement.objects.create(
                department=self.mitte, name=name, needed=needed, sort_order=order
            )
            function.types.set([self.qualifications[code] for code in codes])
        crew = [self.crew["atemschutzwart"], self.crew["fahrzeugfuehrung"], *self.members["einsatz-mitte"]]
        drills = (210, 28, 300, -12, 75, 160, 240, -40, 120, None)
        for index, (member, drill) in enumerate(zip(crew, drills, strict=False)):
            self._give(member, "AGT")
            self._give(member, "UW-A", left=40 + index * 25)
            self._give(member, "G26.3", left=-20 if index == 5 else 200 + index * 60)
            if drill is not None:
                self._give(member, "BÜ", left=drill)
        for index, member in enumerate(crew[6:10]):
            self._give(member, "MA")
            if index != 3:  # ohne Führerschein: Hinweis im Sitzplan
                self._give(member, "FS-C", left=(700, 55, 900)[index])
        for member in crew[1:5]:
            self._give(member, "TF")
        for username in ("einsatzleitung", "zugfuehrung"):
            self._give(self.crew[username], "GF", ago=2400)

    def _training(self):
        """Ein Lehrgangsdienst mit Anwesenden zum Erfassen, einer in der Zukunft und ein eingereichter Nachweis."""
        import io

        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image, ImageDraw

        from qualifications.submissions import submit
        from servicebook.models import Attendance
        from training.models import TrainingSession
        from training.workflow import sync_linked_service

        for offset, title in ((-4, "Belastungsübung Übungsstrecke"), (9, "Belastungsübung Nachholtermin")):
            session = TrainingSession.objects.create(
                title=title,
                date=self._day(offset),
                start_time=time(18, 0),
                end_time=time(21, 0),
                location="Atemschutzübungsstrecke Musterkreis",
                department=self.mitte,
                created_by=self.accounts["einsatzleitung"],
                status=TrainingSession.Status.PUBLISHED,
                awards_type=self.qualifications["BÜ"],
            )
            sync_linked_service(session)
            if offset < 0:
                session.refresh_from_db()
                for index, member in enumerate(self.members["einsatz-mitte"][:7]):
                    Attendance.objects.create(
                        person=member, service=session.servicebook_entry, state="E" if index == 4 else "A"
                    )
        image = Image.new("RGB", (900, 600), "white")
        ImageDraw.Draw(image).text((60, 60), "Musterbescheinigung (Demonstration)", fill="black", font_size=36)
        buffer = io.BytesIO()
        image.save(buffer, "PNG")
        submit(
            self.accounts["fahrzeugfuehrung"],
            self.crew["fahrzeugfuehrung"],
            kind=self.qualifications["UW-A"],
            acquired=self._day(-3),
            upload=SimpleUploadedFile("bescheinigung.png", buffer.getvalue(), "image/png"),
        )

    def _briefings(self):
        from operations.models import Briefing, BriefingParticipant

        for title, topic, days_ago, repeat_in in (
            ("Unfallverhütung im Einsatzdienst", "Schutzausrüstung, Absitzen, Verkehrsabsicherung", 340, 25),
            ("Einweisung Motorsäge", "Sicherheitsabstand, Schnittschutz, Kettenbremse", 40, 325),
        ):
            starts = self._at(self._day(-days_ago), 19, 30)
            briefing = Briefing.objects.create(
                department=self.mitte,
                title=title,
                kind="Unterweisung",
                topic=topic,
                starts_at=starts,
                ends_at=starts + timedelta(hours=1),
                repeat_on=self._day(repeat_in),
                leader="Rolf Ahrens",
                place="Gerätehaus Mitte",
                created_by=self.accounts["zugfuehrung"],
            )
            for member in self.members["einsatz-mitte"][:4]:
                BriefingParticipant.objects.create(briefing=briefing, member=member)

    def _contacts(self):
        from contacts.models import Contact, ContactPerson

        for company, city, categories, phone, first, last, function in (
            ("Prüfdienst Beispiel GmbH", "Musterstadt", ["Prüfstelle"], "030 23125 101", "Vera", "Sommer", "Prüfung"),
            (
                "Muster Brandschutztechnik",
                "Beispielhausen",
                ["Lieferant"],
                "030 23125 102",
                "Lars",
                "Winter",
                "Vertrieb",
            ),
            ("Stadtwerke Musterstadt", "Musterstadt", ["Behörde"], "030 23125 103", "Ina", "Herbst", "Bereitschaft"),
        ):
            contact = Contact.objects.create(
                company=company,
                city=city,
                categories=categories,
                phone_work=phone,
                is_supplier="Lieferant" in categories,
                email_work=f"kontakt@{self.email_domain}",
            )
            ContactPerson.objects.create(contact=contact, first_name=first, last_name=last, function=function)

    def _accident(self):
        from accidents.services import submit
        from operations.models import Operation

        operation = Operation.objects.get(keyword="B 2 Küchenbrand")
        submit(
            self.accounts["fahrzeugfuehrung"],
            {
                "department": self.mitte,
                "member": self.members["einsatz-mitte"][2],
                "operation": operation,
                "happened_at": operation.alarm_at + timedelta(minutes=34),
                "place": f"{operation.street}, {operation.city}",
                "description": "Beim Aufrollen des Schlauchs auf nassem Pflaster ausgerutscht.",
                "injury": "Prellung am linken Handgelenk",
                "first_aid": "Gekühlt durch Miriam Koch",
            },
        )
