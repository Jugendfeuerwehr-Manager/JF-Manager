"""Standard-Werkstätten als Vorlage (frei änderbar, löschbar, beliebig viele weitere)."""

from django.db import migrations

DEFAULTS = [
    (
        "Kleiderkammer",
        "pi pi-shopping-bag",
        "Schutzkleidung: Rücklauf, Wäsche beim Dienstleister, Prüfung, zurück ins Regal",
        ["KLD"],
        [
            ("Rücklauf", None, "", False),
            ("Wäsche / Dienstleister", None, "workshop", False),
            ("Prüfen", 30, "", False),
            ("Zurück im Regal", None, "ready", True),
        ],
    ),
    (
        "Atemschutzwerkstatt",
        "pi pi-shield",
        "Masken, Lungenautomaten, Pressluftatmer und Flaschen",
        ["GAS"],
        [
            ("Annahme", None, "", False),
            ("Reinigen & Desinfizieren", None, "workshop", False),
            ("Prüfen", 30, "", False),
            ("Freigabe", None, "ready", True),
        ],
    ),
    (
        "KFZ",
        "pi pi-car",
        "Fahrzeuge: Fristen, Mängel, Werkstatt",
        ["FZG"],
        [("Gemeldet", 60, "", False), ("In der Werkstatt", None, "workshop", False), ("Erledigt", None, "ready", True)],
    ),
    (
        "Gerätewart",
        "pi pi-wrench",
        "Sonstige Geräte, Schläuche, Elektro, Funk",
        ["GSO", "GSL", "GEL", "GFU", "GMP"],
        [
            ("Defekt gemeldet", None, "defect", False),
            ("Reparatur", None, "workshop", False),
            ("Prüfen", 30, "", False),
            ("Zurück auf Fahrzeug/Lager", None, "ready", True),
        ],
    ),
]


def forward(apps, schema_editor):
    Workshop = apps.get_model("equipment", "Workshop")
    Station = apps.get_model("equipment", "WorkshopStation")
    Group = apps.get_model("equipment", "EquipmentGroup")
    if Workshop.objects.exists():
        return
    for order, (name, icon, description, codes, stations) in enumerate(DEFAULTS):
        shop = Workshop.objects.create(name=name, icon=icon, description=description, sort_order=(order + 1) * 10)
        shop.groups.set(Group.objects.filter(code__in=codes))
        for position, (station, due_days, status, done) in enumerate(stations):
            Station.objects.create(
                workshop=shop,
                name=station,
                sort_order=(position + 1) * 10,
                auto_due_days=due_days,
                asset_status=status,
                is_done=done,
            )


class Migration(migrations.Migration):
    dependencies = [("equipment", "0010_workshops")]

    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]
