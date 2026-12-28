# Geräte & PSA – Architektur

Stand: 2026-12-24 (PoC-Branch `poc/mpf-connector`). Ergänzt die Domänen-Doku
[MPF-Connector](../domains/external-sync-mpf.md), die die einzelnen Abgleich-Phasen im Detail beschreibt; den
Abgleich selbst beschreibt [MPF-Abgleich](mpf-sync.md).

## Zweck und Abgrenzung

Das Modul verwaltet **nummerierte Einzelstücke** einer Wehr: Schutzkleidung, Atemschutz, sonstige Geräte, Schläuche,
Elektro, Funk und Fahrzeuge – jeweils mit Zuteilung (Person, Fahrzeug/Laderaum oder Lagerplatz), Prüfpflicht,
Prüfverlauf und Dokumenten.

| | Kleiderkammer (`inventory`) | Geräte & PSA (`equipment`) |
|---|---|---|
| Einheit | Menge je Artikel × Größe × Lagerort | ein Stück mit Nummer/Barcode |
| Vorgänge | Ausgabe/Rücknahme von Mengen, Inventur | Zuteilen, Verladen, Einlagern, Prüfen, Aussondern |
| Prüfpflicht | nein | ja (Prüfarten mit Intervall und Prüfvorlage) |
| MPF | – | Module `KLD`, `GAS`, `GSO`, `GSL`, `GEL`, `GFU`, `FZG` |

Beide Bereiche erklären sich gegenseitig (`EquipmentExplainer`) und stehen am Mitglied im Reiter „Ausrüstung“
untereinander. Das Modul ist in Erprobung und ab Werk **aus** (Einstellungen → Module,
`settings_manager/modules.py`): keine Navigation, keine Seiten, API antwortet 404. Beim Ausschalten bleiben die Daten
erhalten.

## Datenmodell

```mermaid
erDiagram
    EquipmentGroup ||--o{ Asset : "gruppiert"
    EquipmentGroup ||--o{ InspectionType : "hat Prüfarten"
    EquipmentGroup ||--o{ GroupAccess : "Rechte je Rolle"
    Asset ||--o{ AssetInspection : "Verlauf"
    Asset ||--o{ InspectionSchedule : "Fälligkeit je Prüfart"
    Asset }o--o| Asset : "verladen auf (Fahrzeug)"
    Asset }o--o| Member : "ausgegeben an"
    InspectionType ||--o{ AssetInspection : "Art"
    InspectionReport ||--o{ AssetInspection : "Nachweis (PDF)"
    StorageLocation ||--o{ Asset : "Lagerplatz (Inventar)"
    Asset ||--o{ Attachment : "Dokumente"
    AssetInspection ||--o{ Attachment : "Dokumente"
```

| Modell | Inhalt | MPF-Gegenstück |
|---|---|---|
| `EquipmentGroup` | Gerätegruppe (Kürzel, Name, Art PSA/Gerät/Fahrzeug) | Modul (`KLD`, `GAS`, …) |
| `Asset` | Stück: Bezeichnung, Typ, Hersteller, Größe, Nummer, Barcode(s), Inventarnummer, Status, Zuteilung (`member` / `vehicle`+`compartment` / `location`), Baujahr, Aussonderung; bei Fahrzeugen `details` (JSON, Feldliste `vehicle_fields.py`) und `fuel_pin` (verschlüsselt) | `<G>_STAMM` |
| `InspectionType` | Prüfart mit Intervall und Prüfvorlage (`checklist`: Zahl mit Soll-Bereich, Ja/Nein, Text) | `PAR_PRUEF`, `PAR_PRUEF_WERTE_L2` |
| `AssetInspection` | Prüfung, Reinigung oder Reparatur mit Ergebnis, Messwerten, Prüfer, optionalem Prüfbericht | `<G>_PRUEF` (+`_WERTE_L2`), `KLD_REIN`, `<G>_REPA` |
| `InspectionSchedule` | materialisierte Fälligkeit je Stück × Prüfart (`services.recompute`) | – (abgeleitet) |
| `InspectionReport` | hochgeladener Prüfbericht eines Dienstleisters (PDF) | Dokument an jeder Prüfung |
| `inventory.StorageLocation` | Lagerplatz = Lagerort der Inventarverwaltung (einzige Pflegestelle); am Stück `storage_location` + Bezeichnung als Text `location` (`equipment/locations.py`) | Text in `<G>_STANDORT` (≤ 30 Zeichen) |
| `AssetSet` | Set/Bundle (z. B. Loop-System): zusammen ausgeben, zurücknehmen, prüfen; Bestandteile tauschbar | – (jedes Stück einzeln in MPF) |
| `GroupAccess` | beschränkt eine Rolle auf Gerätegruppen bis Stufe ansehen/prüfen/verwalten | Modulrechte `BEN_RECHT` |
| `catalogs.ValueListEntry` | Auswahllisten (Bezeichnung, Typ, Gruppe, Aussonderungsgrund …) | `PAR_VORGABE` |

**Fälligkeit** wie MPF: Je Stück und Prüfart zählt der jüngste Eintrag. Offen (OK = 0 ohne Handzeichen) oder nicht
bestanden → dessen Datum; bestanden mit „gültig bis“ → dieses; sonst Prüfdatum + Intervall; ausgesondert → keine.

**Standort-Regel:** Ein Stück ist entweder bei einer Person, auf einem Fahrzeug (mit Geräteraum) oder an einem
Lagerplatz. Lagerplätze sind die Lagerorte der Inventarverwaltung – es gibt kein zweites Modell und keine zweite
Pflegestelle. Jeder Lagerort hat eine eindeutige Bezeichnung für MPF (Pfad „Wache / Regal 7“, über 30 Zeichen nur
der Name, bei Gleichheit „(2)“). „Einlagern“ beendet Ausgabe und Verladung und setzt die Bezeichnung als Standort.
Umbenennen oder Verschieben im Inventar zieht den Standort aller Stücke nach (einzeln gespeichert → MPF). Kommt aus
MPF ein Standort-Text, wird er mit dem passenden Lagerort verknüpft; ohne Treffer bleibt er Text und lässt sich unter
Stammdaten → Lagerplätze als Lagerort anlegen.

## Rechte

- Django-Rechte `equipment.view_asset`, `change_asset`, `add_asset`, `view_assetinspection`, `add_assetinspection`,
  `view/change_inspectiontype`, `catalogs.*_valuelistentry`.
- Wirksam ist immer: Recht in der **Abteilung des Stücks** ∩ Stufe für die **Gerätegruppe** (`equipment/api/permissions.py`:
  `filter_visible`, `may_change`, `may_inspect`, `may_create`). Die Detailansicht liefert `may.*` für die Knöpfe.
- Tank-PIN: lesbar für alle, die das Fahrzeug sehen (zum Tanken), nur auf Abruf (`GET assets/{id}/fuel-pin/`,
  `Cache-Control: no-store`); ändern nur mit `may_change`. Nie in Ausgangsereignissen.
- Lagerplätze pflegen: in der Inventarverwaltung (deren Rechte); Text-Standorte als Lagerort anlegen braucht
  `inventory.add_storagelocation`.

## Schnittstellen (REST, `/api/v1/`)

| Endpunkt | Zweck |
|---|---|
| `equipment/overview/` | Aufgaben (überfällig, defekt, Aussonderung), Gruppen, Fahrzeuge, letzte Prüfungen |
| `equipment/assets/` (+ `facets/`, `bulk/`, `lookup/`, `{id}/…`) | Bestand mit Facetten (Gruppe, Status, Wo, Lagerplatz), Mehrfachaktionen, Detail, Anlegen/Bearbeiten/Aussondern, Dokumente, Tank-PIN, Beladungskontrolle |
| `equipment/due/` | Fälligkeitsliste (Gruppierung, CSV, Laufzettel) |
| `equipment/vehicles/` | Fahrzeuge mit Beladung |
| `equipment/inspections/{id}/` | Prüfeintrag mit Messwerten, Bericht, Dokumenten |
| `equipment/reports/` | Prüfbericht-Import: PDF lesen → Stücke erkennen → je Stück Prüfart/Ergebnis erfassen |
| `equipment/inspection-types/` | Prüfarten und Prüfvorlagen pflegen |
| `equipment/rooms/` (+ `{id}/store/`, `adopt/`) | Lagerplätze (= Inventar-Lagerorte) mit Zählern, Stücke einlagern, Text-Standorte als Lagerort anlegen |
| `equipment/sets/` (+ `lookup/`, `{id}/inspect/`, `swap/`, `assign/`, `release/`) | Sets bilden/ändern, gemeinsam prüfen, Bestandteil tauschen |
| `equipment/assets/batch-rows/`, `inspect-batch/` | Serienprüfung mit Messwerten je Stück |
| `equipment/work-orders/` (+ `packages/`, `plan/`, `move/`, `recall/`, `{id}/replacement/`, `{id}/swap-back/`, `swap-backs/`) | Aufträge, Arbeitspakete, Rückruf, Ersatz und Rücktausch |
| `equipment/fills/` | Füllprotokoll der Atemluftflaschen; Einträge werden nicht geändert, sondern durch neue berichtigt |
| `catalogs/values/` | Auswahllisten |

## Prüfbericht-Import

`equipment/reports.py` liest den Text des PDFs (pypdf im Layout-Modus, sonst eingebauter Leser) und sucht **die
eigenen Codes** (Barcode, Barcode 2, Inventarnummer) als ganze Wörter – unabhängig vom Aufbau des Berichts. Je Treffer
entsteht ein Block bis zum nächsten Treffer; daraus: Kurzfassung, Hinweise auf Mängel/Einschränkungen, Wäsche,
abweichender Träger, Prüfdatum. Beschriftete Nummern (EAN, Kunden-/Projektnummer) und die Legende im Seitenfuß werden
ignoriert. Der Bericht hängt danach als Nachweis an jeder erfassten Prüfung; ein zweiter Upload desselben Berichts
wird erkannt.

## Oberfläche

`/geraete` mit Reitern Übersicht, Bestand, Prüffristen, Fahrzeuge, Stammdaten (Prüfarten, Auswahllisten,
Lagerplätze); dazu `/geraete/finden` (Scan, Serienprüfung) und `/geraete/laufzettel`. Dateien öffnen sich in der
Dateivorschau der App (`components/common/FileViewer.vue`, PDF mit pdf.js gezeichnet), nicht in einem Pop-up.

**Bestands-Browser:** Baum nach Artikel (Gruppe → Artikel → Größe), Raum oder Fahrzeug (→ Laderaum), Zähler und
Fälligkeit je Knoten (`GET assets/tree/`, `equipment/articles.py`); ein Knoten liefert die Listenfilter für genau seine
Stücke. **Artikel** (`Article`) sind nur im JF Manager: ihre gemeinsamen Felder (`Article.SHARED_FIELDS`) werden beim
Speichern in jedes Stück geschrieben, damit MPF weiter vollständige Einzelstücke hat. Vorschläge entstehen aus
gleicher Gruppe/Bezeichnung/Typ/Hersteller (`articles/suggestions/`, `adopt/`).

**Werkstätten** (`/werkstaetten`, `equipment/workshops.py`): `Workshop` (zuständig über Gerätegruppen und Artikel;
Artikel vor Gruppe), `WorkshopStation` (frei wählbar; `auto_due_days` plant fällige Prüfungen als Auftrag ein,
`asset_status` setzt den Status des Stücks beim Hineinlegen – geht nach MPF –, `is_done` schließt), `WorkOrder`
(Herkunft Rücklauf/Mangel/Fälligkeit/von Hand; `due_date` ist die Frist, `planned_for` der frei wählbare Termin im
Werkstattkalender). Je Stück und Prüfart gibt es höchstens einen offenen Prüfauftrag; er schließt erst mit einer
bestandenen Prüfung. Ein defektes Stück verlässt die Werkstatt nur nach bestandener Prüfung oder Reparatur
(`release_blocker`), „bestanden“ verlangt alle Zahlen- und Ja/Nein-Prüfpunkte im Soll (`inspections.record`). Der Kalender
nutzt dieselben Komponenten wie der Übungsdienst (`components/common/calendar/`). Rücklauf per Scan (`workshops/intake/`), Mängel als Auftrag
(`work-orders/`, `source=defect`). Fahrten-/Tankbuch: `VehicleLogEntry` (`vehicle-log/`), noch ohne MPF-Abgleich.

**Arbeitspakete** (`workshops.packages`) werden berechnet: Rückläufe, Rückrufe und Fehlendes nach Anlass, Prüfungen nach
Prüfart, Artikel und Termin. **Prüfkalender** (`/werkstaetten/pruefkalender`) und **Serienprüfung**
(`/werkstaetten/serienpruefung`) zeigen alle Werkstätten, die man sehen darf. **`MissingItem`** hält ein bei der
Beladungskontrolle fehlendes Stück fest; solange es offen ist, gilt das Fahrzeug als unvollständig.

## Abgleich mit MPF

Alle Änderungen am Bestand laufen über Signale in die Outbox (`external_sync/mpf/signals.py`,
`serialize_asset`/`serialize_inspection`), der Connector schreibt sie in die jeweiligen `<G>_*`-Tabellen. Was aus MPF
kommt, wird gebündelt angewendet (`external_sync/mpf/equipment.py`: `apply_assets`, `apply_inspection_types`,
`apply_inspections`). Einzelheiten: [MPF-Abgleich](mpf-sync.md).
