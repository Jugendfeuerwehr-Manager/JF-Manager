# Adressbuch, Ehrungen und Einsätze – Architektur

Stand: 2026-12-24 (PoC). Module, die im Zuge der MPF-Ablösung dazugekommen sind (Phase I und K). Nutzungs-
szenarien: [usage-scenarios.md](usage-scenarios.md); Abgleich allgemein: [mpf-sync.md](mpf-sync.md).

## Ein- und Ausschalten

Alle Module aus dem Feuerwehr-PoC sind in Erprobung und ab Werk **aus**: Geräte & PSA (mit Werkstätten, Prüfungen und
Fahrzeugen), Einsätze, Einweisungen, Einsatzbereitschaft, Unfallmeldungen, Ehrungen & Beförderungen, Adressbuch und die MPF-Anbindung. Die Systemverwaltung
schaltet sie einzeln unter Einstellungen → Module ein; dort tragen sie den Hinweis „Erprobung“. Ein Sportverein sieht
damit nichts davon.

- Die Liste steht in `settings_manager/modules.py` (`default=False, preview=True`). Eine neue Funktion, die nur
  Einsatzabteilungen brauchen, bekommt dort einen Eintrag oder gehört zu einem vorhandenen Modul.
- Ist ein Modul aus, antwortet seine API mit 404 (`module_disabled`), auch für Superuser.
- Ein gespeicherter Schalter geht vor. Eine PoC-Installation, die ein Modul schon benutzt, behält es nach dem Update.
- Im Testlauf schaltet `jf_manager_backend/test_runner.py` die Erprobungsmodule ein. Die ausgelieferten
  Voreinstellungen prüft `settings_manager/test_modules.py`.

## Adressbuch (`backend/contacts`)

**Zweck:** Behörden, Firmen, Hersteller, Prüfstellen und Lieferanten an einer Stelle, mit Ansprechpersonen. Geräte
und Prüfungen verweisen darauf (Hersteller, Lieferant, Prüfstelle), statt den Namen als Text zu wiederholen.

| Modell | Inhalt | MPF |
|---|---|---|
| `Contact` | Firma/Name, Anschrift, Telefon/Mobil/Fax/E-Mail (geschäftlich und privat), Internet, Adressarten (Liste), „Verwendung in MPF“ (nur Anzeige), Bemerkung, Archiv-Datum. Lieferant (`is_supplier`): Kundennummer, Kreditor, USt-IdNr., Zahlungs-/Lieferbedingungen, Rabatt, Onlineshop, Bankverbindung | `ADR_STAMM` bzw. `LIF_STAMM` |
| `ContactPerson` | Ansprechperson mit Funktion, Telefon, E-Mail, Reihenfolge | `ADR_ANSPR`/`LIF_ANSPR` |
| `Place` | PLZ, Ort, Ortsteil, Vorwahl – Vorschlag beim Erfassen von Adressen | `PAR_ORT` |
| `Asset.manufacturer_contact`, `Asset.supplier_contact`, `AssetInspection.place_contact` | Verweise aus Geräte & PSA | `*_HERSTELLER_INDEX`, `*_LIEFERANT_INDEX`, `*_PRUEF_ORT_INDEX` |

- **Rechte:** `contacts.view_contact` (lesen), `add/change/delete_contact` (pflegen), `contacts.change_place` (Orte).
  Organisationsweit, nicht je Abteilung. MPF-Rechte der Module `ADR`/`LIF` werden als Vorschlag übersetzt.
- **REST:** `/contacts/` (Suche `q`, `kind=supplier|address`, `category`, `archived=1`), `/contacts/{id}/archive/`,
  `/contacts/{id}/links/` (wo verwendet), `/contacts/categories/`, `/contacts/places/?q=PLZ`.
- **Löschen:** Eine mit Geräten/Prüfungen verknüpfte Adresse wird nicht gelöscht, nur archiviert. Im JF Manager
  gelöscht → in MPF archiviert (sie kann dort an Stücken hängen, die der JF Manager nicht kennt).
- **Oberfläche:** `/adressbuch` – Liste mit Suche (auch Ansprechpersonen), Reitern Alle/Lieferanten/Archiv und Filter
  Adressart; Detail mit Anruf-/Mail-Links, Karte (OpenStreetMap-Suche), Ansprechpersonen, Konditionen und „Verwendet
  bei“. In der Stückansicht sind Hersteller und Lieferant Links ins Adressbuch; im Bearbeiten-Dialog wählbar.

## Ehrungen und Beförderungen (`backend/awards`)

**Zweck:** Wer ist dieses Jahr für eine Ehrung oder Beförderung fällig? Die Regeln pflegt die Wehr (heute in MPF), der
JF Manager rechnet und trägt das Ergebnis in den Werdegang ein.

```mermaid
flowchart LR
    R[(AwardRule\naus PAR_EHR / PAR_BEFOERD)] --> E[engine.proposals\nStichtag 31.12.]
    M[(Mitglied: Eintritt, Geburtstag,\nDienstgrad, Einheit)] --> E
    H[(Werdegang: Ehrungen,\nDienstgrade seit)] --> E
    Q[(Lehrgänge)] --> E
    E --> L[Liste: fällig / im Folgejahr]
    L -- Eintragen --> W[Event Ehrung bzw. Dienstgrad\n+ Member.rank] --> P[(MPF PER_HIST)]
```

- **Regel (`AwardRule`):** Ehrung (Dienstjahre, „zählt ab Alter“, Voraussetzungen/Ausnahmen wie „hat Ehrung X“,
  „nicht in Einheit Y“) oder Beförderung (bisheriger Dienstgrad, Jahre darin, Dienstjahre, Mindestalter, Pflicht-/
  sonstige Lehrgänge, Dienststellung, Geschlecht). Regeln aus MPF tragen `external_id` und sind hier nur lesbar.
- **Auswertung (`awards/engine.py`):** je Regel Prüfpunkte erfüllt/nicht erfüllt/nicht prüfbar. Status `due` (alles
  erfüllt), `next_year` (nur Zeitbedingungen fehlen ≤ 1 Jahr), `incomplete` (Eintritts-, Geburts- oder
  Dienstgraddatum fehlt – nicht vorgeschlagen, nur gezählt), `open`.
- **Rechte:** sehen mit `members.view_event` in der Abteilung; Eintragen mit `members.add_event`, Beförderung
  zusätzlich `members.change_member`. Eigene Regeln mit `awards.add/change/delete_awardrule`.
- **REST:** `/awards/rules/`, `/awards/proposals/?year=`, `/awards/proposals/grant/` (Mitglied, Regel, Datum).
- **Oberfläche:** `/mitglieder/ehrungen` – Reiter Alle/Ehrungen/Beförderungen, je Zeile Prüfpunkte als Chips und
  „Ehrung eintragen“ bzw. „Befördern“.

## Einsätze und Einweisungen (`backend/operations`)

**Zweck:** Einsatzbericht vom Handy an der Einsatzstelle bis zum abgeschlossenen Bericht, mit Atemschutz-Nachweis nach
FwDV 7 und automatischer Prüf-Vormerkung der benutzten Geräte. Dazu Einweisungen mit Rückmeldung und Wiederholung.

```mermaid
stateDiagram-v2
    [*] --> Laufend: Einsatz anlegen (Stichwort, Ort, Alarm = jetzt)
    Laufend --> Laufend: Fahrzeugführung schreibt den Fahrzeugbericht (Besatzung, Atemschutz, Zeiten)\nFunkzentrale ergänzt Kräfte im Gerätehaus und Tagebuch
    Laufend --> Abgeschlossen: Abschließen (Atemschutz bestätigen)
    Abgeschlossen --> Abgeschlossen: Änderung nur mit Begründung (OperationChange)
    Abgeschlossen --> [*]
    note right of Abgeschlossen
      Geräte, PA und Masken:
      geplanter Termin "Nach Einsatz prüfen"
      in den Fälligkeiten des Gerätewarts
    end note
```

| Modell | Inhalt | MPF |
|---|---|---|
| `Operation` | Abteilung, Nummer, Kategorie, Art, Stichwort, Alarmierung, Leitung, Notruf/Alarm/Ende, Ort (Objekt, Straße, PLZ, Ort, Koordinaten), Lage, Ursache, Verlauf, Wetter, Bericht, Gerettete/Verletzte/Tote/Tiere, Status, Abschluss | `EIN_STAMM` |
| `OperationVehicle` | Fahrzeug mit Statuszeiten (aus, an, ab, ein) und Kilometern | `EIN_FAHRZ` |
| `OperationPerson` | Abschnitt einer Person: Mitglied, Ort, Fahrzeug, Sitzplatz, Aufgabe, Zeiten (mehrere je Person möglich); Atemschutz: PA, Maske, Druck, Minuten, bestätigt von/am | `EIN_PERS` (`PER_MERKMAL_AS`) |
| `OperationUnit` | Einheit einer anderen Wehr mit Stärke, ohne Personalien | – |
| `ReportTemplate`, `ReportTemplateVersion`, `ReportTextBlock` | Berichtsvorlagen je Abteilung oder Organisation, eingefrorene Versionen, Textbausteine | – |
| `SeatPlan`, `SeatPlanAssignment` | Sitzplan (Plätze mit Reihe und Atemschutz) je Abteilung oder Organisation und seine Fahrzeuge | – |
| `OperationConfirmation` | versendete Einsatzbestätigung: Mitglied, Zeiten, Aufschlag, Versandstand; nicht das Dokument | – |
| `OperationReport` | Fahrzeugbericht oder Gesamtbericht mit Vorlagenversion, Antworten und Text | (Berichtstext) |
| `OperationEquipment` | eingesetztes Gerät, „nach Einsatz prüfen“ | `EIN_MAT` |
| `DiaryEntry` | Einsatztagebuch | `EIN_TBUCH` |
| `OperationChange` | Änderung nach Abschluss mit Begründung | (`SPERR_DATUM`) |
| `Briefing`, `BriefingParticipant`, `BriefingMaterial` | Einweisung mit Wiederholungsdatum, Teilnahme und Rückmeldung (verstanden/Rückfrage), behandelte Geräte | `EIW_STAMM`, `EIW_PERS`, `EIW_MAT` |

- **Rechte (je Abteilung):** `operations.view/add/change/delete_operation`; `operations.finalize_operation`
  (abschließen, Atemschutz bestätigen, nach Abschluss ändern); `operations.write_vehicle_report` (nur Fahrzeugberichte);
  `operations.view/add/change_reporttemplate` und `…_reporttextblock` (Vorlagen); `operations.add/change_seatplan`
  (Sitzpläne, gelesen mit `view_operation`); `operations.view/add/change/delete_briefing`.
  Rückmeldung zur Einweisung: jedes Mitglied mit bestätigter Kontoverknüpfung, nur für sich. Mitglieder buchen sich
  nicht selbst in Einsätze ein.
- **Besatzung:** `operations/access.py` bestimmt, wer am Einsatz stehen darf: Mitglieder der eigenen Abteilung und, mit der
  Einstellung `service__cross_department_crew` (ab Werk aus), die anderer Einsatzabteilungen. Jugend- und
  Kinderabteilungen kommen nie vor. `crew-candidates/?vehicle=` nennt dazu, ob ein Führerschein der Fahrzeugklasse
  nachgewiesen ist und ob alle Nachweise mit „Für Atemschutz nötig“ gültig sind (`respiratory_ready`). Was fehlt, steht nie
  in der Antwort.
- **Sitzpläne:** `operations/seats.py` hält Vorlagen und Regeln. Maschinist und Einheitsführung gehören in jeden Plan. Ohne
  Zuordnung entscheidet die Besatzung in den Stammdaten des Fahrzeugs. Besetzte Plätze bleiben am Einsatz sichtbar, auch
  wenn der Plan sie nicht mehr hat.
- **Einsatzbestätigung:** `operations/confirmations.py`. Zeiten je Person: eigene, sonst Alarm bis Einrücken des Fahrzeugs,
  sonst Einsatzende. Aufschlag aus `service__confirmation_extra_minutes` (60). Verlangt `change_operation`. Word entsteht im
  Request, das PDF im RQ-Worker mit LibreOffice (`documents/services/pdf.py`); je Person geht eine Mail mit nur dem eigenen
  Blatt an die Adresse des Mitglieds, sonst an die des bestätigten Kontos, nie an Eltern. Ohne PDF-Umwandlung (`JF_PDF=off`, Standard) bleibt Word.
- **REST:** `/operations/` (+ `people/`, `vehicles/`, `units/`, `equipment/`, `diary/`, `confirm/`, `finalize/`,
  `crew-candidates/`, `vehicle-options/`, `vehicles/{id}/report/`, `report/`, `cost-export/`), `/operations/report-templates/`,
  `/operations/{id}/confirmations/` (+ `download/`), `/operations/seat-plans/` (+ `options/`, `assign/`),
  `/operations/text-blocks/`, `/operations/briefings/` (+ `due/`, `{id}/answer/`).
- **Oberfläche:** `/einsaetze` (Liste + Detail, „Einsatz anlegen“ in drei Feldern), Fahrzeugbericht
  (Tablet), Druckansicht, `/einsaetze/auswertung`, `/einsaetze/vorlagen`, `/einsaetze/sitzplaene`, `/einweisungen` (Liste mit fälligen Wiederholungen, Dialog mit Teilnehmenden und Antworten).
- **MPF:** Einweisungen gehen vollständig nach MPF (`EIW_STAMM` mit `EIW_PERS` inkl. Rückmeldung und `EIW_MAT`;
  Objekttyp `briefing`; Teilnehmende/Geräte ohne MPF-Gegenstück werden ausgelassen). Einsätze: Das Zurückschreiben ist
  vorbereitet (Feldzuordnung oben), aber noch nicht gebaut: Für `EIN_STAMM` müssen die Codes von `EIN_KATEGORIE`/
  `EIN_TYP` und die Tagebuch-Codes am MPF-Client gegen die Kopie bestimmt werden.

## Einsatzbereitschaft (Modul `readiness`, App `qualifications`)

`FunctionRequirement` hält je Abteilung eine Funktion, ihren Bedarf und die nötigen Qualifikationstypen.
`qualifications/readiness.py` zählt, wer alle gültig hat. Medizinische Typen entfernt der Server ohne
`members.view_member_health` vor der Auswertung und nennt die Zahl „vorläufig“, damit sie nichts über einzelne Personen
verrät. Ist das Modul aus, bleiben Qualifikationen und Sammelerfassung erhalten; Bereitschaft, Matrix, „Meine Nachweise“
und das Einreichen entfallen.

- **Rechte:** Bedarf festlegen mit `qualifications.manage_functionrequirement` (Einsatzleitung, Zugführung).
- **REST:** `/readiness/`, `/qualifications/bulk/`, `/qualifications/submissions/` (+ `file/`, `decide/`), `/my/evidence/`
  für Verwaltungskonten, `/portal/evidence/` für Portalkonten.
- **Erinnerung:** 90 und 30 Tage vor Ablauf (`notifications/qualification_producers.py`).

## Unfallmeldungen (Modul und App `accidents`)

`AccidentReport` hängt an Einsatz oder Dienst. Personenbezogene und medizinische Texte sind verschlüsselt.

- **Rechte (je Abteilung):** `add_accidentreport` meldet, `view_accidentreport` liest, `change_accidentreport` bearbeitet und
  schließt ab. Das Leserecht hat ab Werk nur die Rolle „Unfallmeldungen“, die nicht delegiert werden kann.
- **Nachweis:** Anlegen, Öffnen und Ändern erzeugen einen Eintrag im Export-Audit.
- **REST:** `/accidents/`, `/accidents/{id}/`, `/accidents/options/`. **Oberfläche:** `/unfallmeldungen`.
- **Aufbewahrung:** `accident_report_days`, 1827 Tage nach dem Unfall
  ([data-retention.md](../operations/data-retention.md)). Offene Meldungen bleiben.
