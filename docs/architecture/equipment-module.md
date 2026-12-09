# Geräte & PSA – Architektur

Stand: 2026-12-09 (PoC-Branch `poc/mpf-connector`). Ergänzt die Domänen-Doku
[MPF-Connector](../domains/external-sync-mpf.md), die die einzelnen Abgleich-Phasen im Detail beschreibt; den
Abgleich selbst beschreibt [MPF-Abgleich](mpf-sync.md).

## Zweck und Abgrenzung

Das Modul verwaltet **nummerierte Einzelstücke** einer Wehr: Schutzkleidung, Atemschutz, sonstige Geräte, Schläuche,
Elektro, Funk und Fahrzeuge – jeweils mit Zuteilung (Person, Fahrzeug/Laderaum oder Geräteraum), Prüfpflicht,
Prüfverlauf und Dokumenten.

| | Kleiderkammer (`inventory`) | Geräte & PSA (`equipment`) |
|---|---|---|
| Einheit | Menge je Artikel × Größe × Lagerort | ein Stück mit Nummer/Barcode |
| Vorgänge | Ausgabe/Rücknahme von Mengen, Inventur | Zuteilen, Verladen, Einlagern, Prüfen, Aussondern |
| Prüfpflicht | nein | ja (Prüfarten mit Intervall und Prüfvorlage) |
| MPF | – | Module `KLD`, `GAS`, `GSO`, `GSL`, `GEL`, `GFU`, `FZG` |

Beide Bereiche erklären sich gegenseitig (`EquipmentExplainer`) und stehen am Mitglied im Reiter „Ausrüstung“
untereinander. Das Modul ist abschaltbar (Einstellungen → Module, `settings_manager/modules.py`): aus = keine
Navigation, keine Seiten, API antwortet 404; die Daten bleiben erhalten.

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
    StorageRoom ||..o{ Asset : "Name = Asset.location"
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
| `StorageRoom` | Geräteraum (Stammdaten, ≤ 30 Zeichen) | Text in `<G>_STANDORT` |
| `GroupAccess` | beschränkt eine Rolle auf Gerätegruppen bis Stufe ansehen/prüfen/verwalten | Modulrechte `BEN_RECHT` |
| `catalogs.ValueListEntry` | Auswahllisten (Bezeichnung, Typ, Gruppe, Aussonderungsgrund …) | `PAR_VORGABE` |

**Fälligkeit** wie MPF: Je Stück und Prüfart zählt der jüngste Eintrag. Offen (OK = 0 ohne Handzeichen) oder nicht
bestanden → dessen Datum; bestanden mit „gültig bis“ → dieses; sonst Prüfdatum + Intervall; ausgesondert → keine.

**Standort-Regel:** Ein Stück ist entweder bei einer Person, auf einem Fahrzeug (mit Laderaum) oder in einem
Geräteraum. „Einlagern“ beendet Ausgabe und Verladung; der Raumname wird zum Standort. Umbenennen eines Raums zieht
den Standort aller Stücke nach (jedes Stück einzeln gespeichert, damit der Abgleich jedes schreibt).

## Rechte

- Django-Rechte `equipment.view_asset`, `change_asset`, `add_asset`, `view_assetinspection`, `add_assetinspection`,
  `view/change_inspectiontype`, `catalogs.*_valuelistentry`.
- Wirksam ist immer: Recht in der **Abteilung des Stücks** ∩ Stufe für die **Gerätegruppe** (`equipment/api/permissions.py`:
  `filter_visible`, `may_change`, `may_inspect`, `may_create`). Die Detailansicht liefert `may.*` für die Knöpfe.
- Tank-PIN: lesbar für alle, die das Fahrzeug sehen (zum Tanken), nur auf Abruf (`GET assets/{id}/fuel-pin/`,
  `Cache-Control: no-store`); ändern nur mit `may_change`. Nie in Ausgangsereignissen.
- Geräteräume pflegen: Stammdaten-Recht (`catalogs.change_valuelistentry` oder `equipment.change_inspectiontype`).

## Schnittstellen (REST, `/api/v1/`)

| Endpunkt | Zweck |
|---|---|
| `equipment/overview/` | Aufgaben (überfällig, defekt, Aussonderung), Gruppen, Fahrzeuge, letzte Prüfungen |
| `equipment/assets/` (+ `facets/`, `bulk/`, `lookup/`, `{id}/…`) | Bestand mit Facetten (Gruppe, Status, Wo, Geräteraum), Mehrfachaktionen, Detail, Anlegen/Bearbeiten/Aussondern, Dokumente, Tank-PIN, Beladungskontrolle |
| `equipment/due/` | Fälligkeitsliste (Gruppierung, CSV, Laufzettel) |
| `equipment/vehicles/` | Fahrzeuge mit Beladung |
| `equipment/inspections/{id}/` | Prüfeintrag mit Messwerten, Bericht, Dokumenten |
| `equipment/reports/` | Prüfbericht-Import: PDF lesen → Stücke erkennen → je Stück Prüfart/Ergebnis erfassen |
| `equipment/inspection-types/` | Prüfarten und Prüfvorlagen pflegen |
| `equipment/rooms/` (+ `{id}/store/`, `adopt/`) | Geräteräume pflegen, Stücke einlagern, Text-Standorte übernehmen |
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
Geräteräume); dazu `/geraete/finden` (Scan, Serienprüfung) und `/geraete/laufzettel`. Dateien öffnen sich in der
Dateivorschau der App (`components/common/FileViewer.vue`, PDF mit pdf.js gezeichnet), nicht in einem Pop-up.

**Geplant (Entwurf „Werkstätten“):** Arbeitsplätze je Werkstatt (Kleiderkammer, Atemschutz, KFZ, Gerätewart) als
Sicht auf denselben Bestand – mit Durchlauf (Annahme → Reinigen → Prüfen → Freigabe), Rücklauf nach dem Einsatz per
Scan, Baum Gruppe → Artikel → Größe → Stück und Fahrzeugakte (Fristen, Mängel, Fahrten, Tank).

## Abgleich mit MPF

Alle Änderungen am Bestand laufen über Signale in die Outbox (`external_sync/mpf/signals.py`,
`serialize_asset`/`serialize_inspection`), der Connector schreibt sie in die jeweiligen `<G>_*`-Tabellen. Was aus MPF
kommt, wird gebündelt angewendet (`external_sync/mpf/equipment.py`: `apply_assets`, `apply_inspection_types`,
`apply_inspections`). Einzelheiten: [MPF-Abgleich](mpf-sync.md).
