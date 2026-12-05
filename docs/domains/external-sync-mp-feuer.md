# MP-FEUER-Connector (PoC)

Bindet die MP-FEUER-Datenbank einer Wehr live und bidirektional an den JF Manager an. Ein Windows-Dienst bei der
Wehr (Repository `MpFeuerConnector`, .NET 10) liest und schreibt MP-FEUER direkt und verbindet sich **ausgehend**
per WSS mit dem JF Manager. Die Merge-Entscheidung trifft der Connector; der Server wendet nur idempotent an.

> **Stand:** Proof of Concept. Der Connector verweigert per Code-Sperre jede Datenbank und jeden Netzdaten-Pfad,
> deren Name nicht auf `_poc` endet. Gearbeitet wird ausschließlich mit Kopien.

## Umfang im PoC

| MP-FEUER | JF Manager | Richtung (Default) |
|---|---|---|
| Personenart × `ABT_STAMM` (`PER`/`JUG`/`KIN`) | `Department` mit `kind` (Auto-Modus legt an) | MPF → JFM |
| `PER/JUG/KIN_STAMM` | `Member` | ↔ |
| erste Zeile `*_EINHEITEN` | `Member.group` (Gruppe in der Abteilung) | ↔ |
| `PER_DIENSTGRAD` | `Member.rank` | ↔ |
| `*_ARCHIV_DAT` | `Member.left_at` | MPF → JFM |
| `JUG/KIN_EB_1/2_*` | `Parent` (+ Kind) | ↔ |
| `*_AUSWEIS_NR`, `*_BEMERKUNG_1` | `identityCardNumber`, `notes` | aus (sensibel) |
| `*_FUNKTIONEN` (Mehrfachwerte) | aktive `SpecialTask` des Mitglieds (Typ per Name, beginnt/endet am Tag der Änderung) | ↔ |
| `PER_EIN/ASU_TAUGLICH`, `*_UEB_TAUGLICH` | `Member.fit_for_duty/fit_for_respiratory/fit_for_exercise` (nur mit Gesundheitsrecht sichtbar) | MPF → JFM |
| `UPE/UJU/UKI_STAMM` (Zeit, Thema, Ort, Bericht) | `servicebook.Service` in der zugeordneten Abteilung (ab `Exercises.Since`) | ↔ |
| `UPE_PERS`/`UJU_JUG`/`UKI_KIN` | `Attendance`: Zeile ohne Merkmal = „A“, mit `EN/DA/KR/UR/LE` = „E“; „F“ hat in MP-FEUER keine Zeile | ↔ |
| `UJU/UKI_AUSB` (`PER_STAMM`) | `StaffAttendance` über die bestätigte Konto-Verknüpfung Benutzer ↔ Mitglied | ↔ |
| `*_LEITUNG` (Freitext, 30) | Namen der `operations_manager` | JFM → MPF (leer = keine Angabe) |
| `PAR_LEHRG`, `PER_LEHRG` (+ Dokumente) | `QualificationType` / `Qualification` (Datum = Lehrgangsende, `passed` aus `PER_LEHRG_OK`) | MPF → JFM |
| `PAR_PRUEF` (Modul `PER`) | `QualificationType` (Gültigkeit aus Intervall, `is_medical` per Muster) | MPF → JFM |
| `PER_PRUEF` | `Qualification` (`passed` aus `PER_PRUEF_OK`, Ablauf aus `PER_GUELTIG_BD` oder Intervall) | MPF → JFM |
| `PER_DOKU` an `PER_PRUEF` + DMS-Datei | `Attachment` an der Qualification (`sha1`, `external_ref`) | MPF → JFM |

Richtung je Feld (`→`, `←`, `↔`, `aus`), Neuanlage je Richtung, Löschmodus (archivieren/löschen/ignorieren) und
Konfliktpolicy (neuester gewinnt, MPF gewinnt, JFM gewinnt, zur Prüfung) stellt die Config-UI des Connectors ein.

## Bausteine im Backend (`backend/external_sync/`)

| Datei | Aufgabe |
|---|---|
| `models.py` | `SyncJob.Provider.MP_FEUER`, `ConnectorDevice`, `EnrollmentToken`, `SyncOutboxEvent`, `ConnectorInbox` |
| `mp_feuer/enrollment.py`, `pki.py` | Einmal-Kopplungscode → Gerätezertifikat, eigene CA (`CONNECTOR_CA_DIR`) |
| `mp_feuer/signals.py` | Change-Capture (`post_save`/`post_delete`/`m2m_changed` → `on_commit` → Outbox) |
| `mp_feuer/origin.py` | `sync_origin`: was der Connector anwendet, erzeugt kein Echo |
| `mp_feuer/apply.py` | `ensure_department` (Auto-Modus), `apply_upsert`, `apply_delete`, `bind_existing`, `snapshot` |
| `mp_feuer/documents.py` | Prüfarten, Prüfungen, Anhänge (Spiegel aus MP-FEUER; Datei zweistufig, Dedup über SHA-1) |
| `mp_feuer/consumer.py` | WSS-Protokoll, Idempotenz über `ConnectorInbox`, Outbox-Pumpe mit ACK |
| `mp_feuer/gateway_auth.py`, `uvicorn_tls.py` | Geräteidentität aus dem Client-Zertifikat (ASGI-TLS-Extension oder Proxy-Header) |
| `jf_manager_backend/asgi.py` | ASGI nur für `/ws/connector/`; die Anwendung bleibt auf uwsgi |
| `api/connector.py` | `POST /api/v1/connector/enroll/` |
| `api/viewsets.py` | `POST sync-jobs/{id}/connector-token/`, `GET …/connector-devices/`, `POST …/connector-devices/{d}/revoke/` |

### Sicherheit und Begründung der Maschinenidentität

AGENTS.md verbietet API-Keys und Token-Anmeldung. Der Connector meldet sich deshalb **nicht** an der API an:

- Eine Person mit `external_sync.change_syncjob` (im Geltungsbereich des Jobs) erzeugt einen Kopplungscode (24 h,
  einmalig, nur der SHA-256 wird gespeichert).
- Der Connector erzeugt lokal ein Schlüsselpaar und schickt nur einen CSR. Der Server signiert mit der Connector-CA
  (Client-Auth, 2 Jahre) und legt ein `ConnectorDevice` mit Fingerprint an.
- Das Zertifikat gilt ausschließlich am Gateway `/ws/connector/`. Das Gateway prüft Kette (TLS), Aussteller, Laufzeit,
  Sperrstatus des Geräts und ob der Job aktiv ist. Gesperrte Geräte (`…/revoke/`) werden sofort abgewiesen.
- Der Enroll-Endpunkt ist `AllowAny` ohne Sitzung (keine Cookies → kein CSRF-Risiko) und gedrosselt (10/min je IP).

### Protokoll (JSON über WSS, Version 1)

| Richtung | Nachricht | Inhalt |
|---|---|---|
| C → S | `hello` | `protocol`, `connector_version` |
| S → C | `welcome` | `device_id`, `job_id` |
| C → S | `status` | `schema_state` (`ok`/`warning`/`write_stopped`/`incompatible`/`paused`), `schema_version`, `details` |
| C → S | `request` | `msg_id`, `action` (`ensure_department`, `apply`, `delete`, `bind`, `snapshot`, `qualification_type`, `qualification`, `attachment`), `payload` |
| S → C | `response` | `msg_id`, `ok`, `data` / `error` (Wiederholung derselben `msg_id` liefert die gespeicherte Antwort) |
| S → C | `change` | `seq`, `object_type`, `operation`, `jfm_id`, `external_id`, `payload` |
| C → S | `ack` | `seq` (der Connector hat das Ereignis dauerhaft im lokalen Eingang abgelegt) |
| C ↔ S | `ping`/`pong` | Herzschlag |

Dateien (`attachment`): erst ohne Inhalt – der Server antwortet `unchanged`/`bound` (gleicher SHA-1 schon vorhanden)
oder `need_content`; dann mit Base64-Inhalt (Bilder bis 30 MB/80 MP, sonst 10 MB; Prüfung durch `upload_safety` wie bei jedem Upload,
SHA-1-Gegenprüfung). Der Inhalt läuft damit über dieselbe mTLS-Verbindung statt über einen eigenen HTTPS-Upload –
ein zweiter, zertifikatsgeschützter HTTP-Endpunkt entfällt.

### Gesundheitsdaten (Art. 9 DSGVO)

`QualificationType.is_medical` (G26, Belastungsübung; der Connector setzt es bei Neuanlage per Muster, danach
entscheidet der JF Manager): solche Qualifikationen – und damit ihre Anhänge, deren Sichtbarkeit aus dem
Qualifications-Queryset folgt – sieht nur, wer `members.view_member_health` in einer Abteilung des Mitglieds hat
(Liste, Detail, Statistik, Dashboard, Anhang/Download). Eine nicht bestandene Prüfung (`passed=False`) sperrt sofort:
sie zählt nie als gültig und beendet ab ihrem Datum jeden älteren Nachweis desselben Typs (aktuelle Nachweise,
Fälligkeiten, Teilnahme-Regeln). Eine spätere bestandene Prüfung macht wieder gültig. Geplant: Betroffene rechtzeitig
per E-Mail benachrichtigen; die Einstufung „Gesundheitsdaten“ setzt künftig der (Atemschutz-)Gerätewart.

Bei `incompatible` oder `paused` lehnt der Server schreibende Requests ab und hält Ausgangsereignisse zurück
(„Outbox puffert“); nach Freigabe wird alles Unbestätigte erneut gesendet.

## Lokaler PoC-Betrieb (Windows, ohne Docker)

```powershell
# Backend (SQLite) und Gateway mit mTLS (ohne Reverse-Proxy)
python manage.py mp_feuer_setup                     # Job anlegen, Kopplungscode ausgeben
python manage.py connector_gateway_cert --out C:\PoC\gateway
python manage.py runserver 127.0.0.1:8000
uvicorn jf_manager_backend.asgi:application --host 127.0.0.1 --port 8443 `
  --ssl-keyfile C:\PoC\gateway\server.key --ssl-certfile C:\PoC\gateway\server.pem `
  --ssl-ca-certs C:\PoC\gateway\ca.pem --ssl-cert-reqs 2 `
  --ws external_sync.mp_feuer.uvicorn_tls:ClientCertWSProtocol --ws-max-size 52428800  # 30-MB-Bild als Base64

# Connector koppeln und starten
MpFeuerConnector.exe enroll --token <code> --server http://localhost:8000 --gateway wss://localhost:8443/ws/connector/
MpFeuerConnector.exe            # Konsole; als Dienst: sc.exe create … obj= "NT SERVICE\MpFeuerConnector"
```

Produktiv (später): Compose-Service `connector-gateway` (uvicorn) hinter Caddy mit
`client_auth { mode require_and_verify; trusted_ca_cert_file … }`; Caddy reicht das Zertifikat als
Base64-DER im Header weiter (`CONNECTOR_CLIENT_CERT_HEADER`). Für mehrere Gateway-Prozesse fragt die Outbox-Pumpe
die Datenbank ab (1 s); ein Channel-Layer ist nicht nötig.

## MP-FEUER-Befunde, auf denen der Connector aufbaut

- Trigger `*_TRG_TSINSERT/TSUPDATE/DELETELOG` setzen `*_CREATED_TS/_UPDATED_TS` und schreiben Löschungen nach
  `SYS_DELETED`. Das Handzeichen kommt aus `CONTEXT_INFO` (Bytes 1–36 = `BEN_ID`, Byte 37 = Transfermodus) über
  `SYS_GET_CURRENT_USER()`. Der Connector setzt `CONTEXT_INFO` auf seinen gesperrten Benutzer „JF Manager Sync“
  (Handzeichen `JFM`) – so sind seine Schreibvorgänge in MP-FEUER erkennbar.
- Der Insert-Trigger setzt nur `*_CREATED_TS`; der Poller nutzt `COALESCE(*_UPDATED_TS, *_CREATED_TS)` mit 15 s
  Überlappung und erkennt Echos/Doppelte am zuletzt gesehenen Stand.
- `PER_GESCHLECHT` ist im Bestand unzuverlässig (alle 106/„M“); das Geschlecht wird aus `*_ANREDE` abgeleitet.
- Mehrfachwerte (`*_EINHEITEN`, `*_FUNKTIONEN`) sind CRLF-getrennt.
- Pflichtspalten ohne Default in `PER_STAMM` außer Schlüsseln: keine (`*_ABT_INDEX` setzt der Connector).
- `PER_PRUEF.PER_INDEX` → Person, Prüfart nur über `PER_PRUEF_KURZ` ↔ `PAR_PRUEF_KURZ`; `PER_GUELTIG_BD` ist meist
  leer (Ablauf = Datum + Intervall, Einheit 103 = Monate, 104 = Jahre).
- Dokumente: `PER_DOKU_DATEI` = `MPFEUERDOC://<SYS_DMS.SYS_ID>/<Name>` → `SYS_AKTIV_REV` = `SYS_DMS_REV.SYS_ID` →
  SHA-1 → `ZDA\<sha[0:3]>\<sha[3:6]>\<sha[6:9]>\<sha>.objdata`. Smartphone-Fotos sind oft MPO (JPEG mit
  Zusatzbildern); `upload_safety` akzeptiert MPO jetzt als JPEG (betraf auch normale Uploads).

## Geräte & PSA (Phase D)

Eigene App `equipment` („Geräte & PSA“), bewusst getrennt von der Kleiderkammer (`inventory`): dort Mengen je
Artikel/Größe/Lagerort samt Inventur, hier nummerierte Einzelstücke mit Zuteilung und Prüfpflicht. Beide Bereiche
erklären sich gegenseitig (`EquipmentExplainer`), am Mitglied stehen sie im Reiter „Ausrüstung“ untereinander.

- Modelle: `EquipmentGroup` (MP-FEUER-Modul KLD/GAS/GSO/GSL/GEL/GFU/FZG), `InspectionType` (`PAR_PRUEF`),
  `Asset` (Stück; Fahrzeuge sind selbst Stücke und zugleich Standort mit Laderaum), `AssetInspection`
  (`*_PRUEF`, `KLD_REIN`, `KLD_REPA`), materialisiert `InspectionSchedule` (eine Fälligkeit je Stück × Prüfart).
- Fälligkeitsregel wie MP-FEUER: Beim Abschluss legt MP-FEUER den Folgetermin als offenen Eintrag an
  (`*_PRUEF_OK = 0` **ohne** Handzeichen = geplant; mit Handzeichen = nicht bestanden). Je Stück und Prüfart
  (Kurzname ohne Groß-/Kleinschreibung) zählt der jüngste Eintrag: offen/nicht bestanden → dessen Datum, bestanden
  mit „gültig bis“ → dieses, sonst Intervall der Prüfart, sonst keine Fälligkeit. Ausgesonderte Stücke
  (`*_ARCHIV_DAT`) haben keine. Gegen eine unabhängige SQL-Auswertung der Kopie geprüft: Zähler je Gruppe
  (überfällig/7/30/90 Tage) stimmen exakt.
- Abgleich: MP-FEUER → JF Manager gebündelt (`equipment_types`, `assets`, `asset_inspections`, je bis zu 200
  Zeilen), billiger Änderungsanzeiger über Anzahl/Zeitstempel. JF Manager → MP-FEUER nur für Schreibgruppen
  (Standard `KLD`): Ausgabe/Rücknahme schreibt `KLD_ZUTEIL_*` im MP-FEUER-Format (Personalnummer, „Nachname
  Vorname“, Abteilung, Datum) und legt beim Wechsel/Rücknahme eine Zeile in `KLD_HIST` an; außerdem Größe, Barcode,
  Inventarnummer, Standort, Status (defekt/Werkstatt), Bemerkung. Aussonderung bleibt in MP-FEUER.
- Rechte: `equipment.view_asset`, `equipment.change_asset`, `equipment.view_assetinspection`; Rollen
  „Gerätewart (Abteilung)“ und „Gerätewart (Organisation)“. Sichtbarkeit je Abteilung des Stücks wie in der
  Kleiderkammer.
- Oberfläche: `/geraete/pruefungen` (Kennzahlen als Filter, Suche, Gruppen-Chips, Prüfart-Filter, Gruppierung nach
  Fälligkeit/Standort/Person/Gerätegruppe/Prüfart, Detailspalte bzw. Drawer am Handy, Auswahl → Laufzettel
  `/geraete/laufzettel` sortiert als Laufweg, CSV), `/geraete/finden` (Kamera-Scan über `BarcodeDetector`, sonst
  Eingabe/Handscanner; Standort und Person groß), Profil › Ausrüstung (PSA mit Fälligkeit, „Stück ausgeben“).
- Persönliche Ausrüstungsliste: Der MPF-Client führt zu jeder Zuteilung eine Zeile in `<P>_AUSR` (Verknüpfung über
  `<P>_VERK_TABELLE`/`<P>_VERK_KEY`; in Laudenbach 143 KLD + 123 GSO = alle 266 Zeilen). Ausgabe/Rücknahme aus dem
  JF Manager löscht bzw. legt diese Zeile in derselben Transaktion wie `KLD_STAMM`/`KLD_HIST` an (Werte aus dem Stück,
  Handzeichen `JFM`). `PER_AUSR` wird deshalb nicht eigenständig synchronisiert.

## Werdegang und Leistungsabzeichen (Phase E)

- `PAR_WETTK`/`PER_WETTK` (Jugendflamme, Leistungsabzeichen, Leistungsspange, Bundeswettkampf …) → Qualifikationstyp
  bzw. Qualifikation wie Lehrgänge: Datum = Wettkampftag, Ort = „ausgestellt von“, Ebene (Kreis/Land) und Freitext
  in der Bemerkung, Bestanden-Flag aus `PER_WETTK_OK`. Nur lesend.
- `<P>_HIST` (Dienstgrad, Dienststellung, Funktion, Ehrung, Sonstiges, je mit Zeitraum) → `members.Event` mit den neuen
  Feldern `title` und `end_date`; der Ereignistyp heißt wie die MP-FEUER-Kategorie (`_KATEGORIE_OW`, sonst Code
  120–123) und gilt organisationsweit. Aktion `member_events` (gebündelt), Löschung über `SYS_DELETED`.
- **Pflege im JF Manager (beidseitig):** Qualifikationen und Werdegang-Einträge gehen als Ausgangsereignis
  (`qualification`, `member_event`) an den Connector (`RecordWriter`):
  - Qualifikation → Zieltabelle aus der Herkunft des Typs: `PAR_LEHRG` → `PER_LEHRG`, `PAR_WETTK` → `PER_WETTK`,
    `PAR_PRUEF` → `PER_PRUEF`. Typen ohne MP-FEUER-Katalog bleiben lokal. Nur Personen aus `PER_STAMM`.
  - Werdegang → `<P>_HIST`, wenn der Ereignistyp ein Werdegang-Typ ist (Dienstgrad, Dienststellung, Funktion, Ehrung,
    Sonstiges oder ein Typ, der schon aus MP-FEUER kam). Andere Ereignisse (z. B. Elterngespräch) bleiben lokal.
  - Neue Einträge: neue GUID, Kurz-/Langname aus dem Katalog, Handzeichen `JFM`, danach `bind`. Bemerkungszeilen
    „Ebene: …“ (Wettkampf) bzw. „Ort: …“ (Werdegang) landen in den eigenen MP-FEUER-Spalten.
  - Löschen löscht die Zeile in MP-FEUER, aber nur bei gezieltem Löschen – nicht, wenn das Mitglied mitgelöscht wird.
  - `QualificationType.category` (Lehrgang, Prüfung/Untersuchung, Abzeichen/Wettkampf, Sonstige) wird aus der Herkunft
    gesetzt und gruppiert die Nachweise im Profil.
- **Geplante Folgetermine:** `PER_PRUEF` mit `OK = 0` ohne Handzeichen ist (wie bei Geräten) der nächste Termin, kein
  Nichtbestehen. Solche Zeilen werden nicht als Qualifikation übernommen (früher fälschlich als „nicht bestanden“).
- Anzeige: Dienstgrade lösen sich ab – ein offener Dienstgrad endet in der Anzeige mit dem Beginn des nächsten, der
  jüngste ist als „aktueller Dienstgrad“ markiert (MP-FEUER schließt alte Dienstgrade meist nicht ab).
- `UJU_AUSB`/`UKI_AUSB` sind Ausbilder je Übung (seit Phase B als Betreuer-Anwesenheit abgeglichen), keine
  Ausbildungsinhalte; für TrainingBlocks gibt es in MP-FEUER keine Quelle.

## Prüfung erfassen (Phase F)

- **Ablauf wie in MP-FEUER:** Gibt es für Stück und Prüfart (Kurzname ohne Groß-/Kleinschreibung) einen offenen
  Termin, wird dieser zum Ergebnis; sonst entsteht ein neuer Eintrag (`equipment/inspections.py::record`). Bei
  „bestanden“ legt der Connector in `<G>_PRUEF` den nächsten Termin als offenen Eintrag an (OK = 0 ohne Handzeichen;
  Datum = „gültig bis“ bzw. Prüfdatum + Intervall aus `PAR_PRUEF`), sofern noch keiner offen ist; der kommt beim
  nächsten Abgleich als geplanter Termin in den JF Manager.
- **Prüfvorlagen und Messwerte:** `PAR_PRUEF_WERTE_L2` → `InspectionType.checklist` (Zahl mit Soll-Bereich/Einheit,
  Ja/Nein, Text); Messwerte je Prüfung ↔ `<G>_PRUEF_WERTE_L2` (Text mit Dezimalkomma, Ja/Nein als 1/0) →
  `AssetInspection.measurements` mit `ok` je Punkt. Abweichungen werden live angezeigt.
- **Handzeichen:** das MP-FEUER-Kürzel der prüfenden Person, wenn ihr Konto verknüpft ist (Phase G), sonst `JFM`.
- **Rechte:** Stufe „Prüfen“ für die Gerätegruppe (`may_inspect`); Detail liefert `may.inspect`.
- **Oberfläche:** „Prüfung erfassen“ am Stück (Dialog mit Prüfpunkten, „Stück als defekt markieren“ bei Mängeln),
  Serienprüfung in der Fälligkeitsliste (Auswahl → als bestanden erfassen, je Prüfart) und im Modus
  „Serienprüfung“ von „Stück finden“ (Prüfart einmal wählen, dann je Stück scannen + „Bestanden“/„Mängel …“).
- Connector-Einstellung `Equipment.InspectionWriteGroups` (Standard: alle Gruppen). Reinigung/Reparatur
  (`KLD_REIN`/`KLD_REPA`) werden noch nicht zurückgeschrieben.

## Benutzer und Rechte (Phase G)

- Connector (`AccountSync`) meldet `BEN_STAMM` (feste Spaltenliste **ohne** `BEN_PASSWORT*`/`BEN_KONTO`, Test im
  Connector), `BEN_RECHT` (Modul × Bereich × Abteilung → 0/1/2), `BEN_ABT` (freigeschaltete Module) und Profile
  (Aktion `accounts`). Der eigene Sync-Benutzer wird ausgelassen; in MP-FEUER gelöschte Konten → `delete account`.
- Server: `ExternalAccount` + `mp_feuer/accounts.py`. Übersetzung über die versionierte Tabelle `rights_map.py`
  (Personal, Übungen, Gerätegruppen, Kataloge, Export; Prüfungen/Bank/Rollenvergabe als **sensibel**).
- **Vorschlag → Freigabe**: Rechte entstehen erst, wenn eine Person mit `departments.can_assign_roles` freigibt
  (Seite „Rollen › Benutzer aus MP-FEUER“). Sensible Rechte nur bei ausdrücklichem Haken. Keine Selbstfreigabe,
  nie Superuser. Neues Konto: inaktiv, ohne Passwort; „Einladen“ aktiviert und sendet den Link zum Passwort-Setzen.
- **Wirksam = Freigabe ∩ aktueller MP-FEUER-Stand**: Entzug/Sperre in MP-FEUER wirkt beim nächsten Abgleich (Sekunden)
  und schrumpft auch die Freigabe; Erweiterungen erscheinen als „Freigabe nötig“.
- Rollen: je Konto und Abteilung eine Gruppe `mpf_rights__<konto>__<abteilung>` (mit `RoleTemplate`), Herkunft
  `RoleGrant(source="mpf")`; lokal vergebene Rollen bleiben unberührt (`capture_untracked_local`/`project_sources`).
- **Rechte je Gerätegruppe** (`equipment.GroupAccess`): Rolle ohne Einträge = alle Gruppen, mit Einträgen nur diese
  bis zur Stufe ansehen/prüfen/verwalten; mehrere Rollen addieren sich. Gilt für Liste, Fälligkeiten, Ändern und
  (Phase F) Prüfen; die Detailansicht liefert `may.change`/`may.inspect` für die Knöpfe.

## Schema-Prüfung

Manifest `schema/mpfeuer-<SYS_DB_VERSION>.json` im Connector-Repo (Spalten, PK, Trigger- und Funktions-Hashes,
DMS-Layout), erzeugt mit `SchemaTool snapshot`. Geprüft wird bei Dienststart, über einen billigen
Struktur-Fingerabdruck in jedem Zyklus (vor jedem Schreib-Batch) und vollständig alle 10 Minuten bzw. sofort bei
Änderung von `SYS_DB_VERSION`, Programmversion (Registry) oder Dienststatus. Reaktionen wie im Umsetzungsplan;
bei „inkompatibel“ hält der PoC den Abgleich vollständig an, damit fehlende Spalten nicht als Leerwerte übertragen
werden.

## Bekannte Grenzen des PoC

- `Member.group` ist ein Einzelwert: nur die erste Einheit wird abgebildet, weitere bleiben in MP-FEUER erhalten.
- Ein Mitglied in mehreren verknüpften Abteilungen wird der ersten zugeordneten Quelle zugeschlagen.
- Elternteile werden nur aus MP-FEUER angelegt; ein im JF Manager neu angelegter Elternteil wird nicht nach MP-FEUER
  geschrieben.
- Prüfungen und Dokumente sind ein Spiegel: Änderungen im JF Manager laufen nicht zurück und werden bei der
  nächsten Änderung in MP-FEUER überschrieben. Dokumente außerhalb von Prüfungen (`PER_DOKU` an Lehrgängen,
  `JUG/KIN_DOKU`) und die Rückrichtung (Upload im JF Manager → ZDA) folgen in Phase C.
- DMS-Ablage: 1210 Revisionen verweisen auf nur 220 verschiedene Dateien (153,5 MB); die Plan-Angabe ~826 MB ist
  die Summe aller Revisionen.
- MP-FEUER führt zu Funktionen kein Beginndatum: übernommene Sonderaufgaben beginnen am Tag der ersten Übernahme.
- Bilder dürfen bis 30 MB und 80 Megapixel groß sein (knapp unter Pillows Dekompressionsbomben-Schwelle); der
  Browser bekommt verkleinerte Fassungen (`preview_url` 1600 px, `thumbnail_url` 400 px, einmal erzeugt und im
  privaten Speicher zwischengespeichert), das Original gibt es per Download. Größeres meldet der Connector.
- Betreuer-Zuordnung: Personen aus MP-FEUER sind Mitglieder; die Verknüpfung mit dem Benutzerkonto eines Betreuers
  ist die vorhandene Konto-Verknüpfung (`portal.AccountLink`) im JF Manager – keine eigene Config-UI-Seite.
- Übungen (`UPE/UJU/UKI_*`) sind im Bestand leer, werden aber beidseitig abgeglichen (Entscheidung Review):
  Anwesenheit und Betreuer je Person als eigenes Feld im 3-Wege-Abgleich. Archivieren in MP-FEUER bzw. Löschen
  im JF Manager behält die Gegenseite (Dienst/Übung wird nicht gelöscht, nur entkoppelt bzw. archiviert).
  Personenzeiten übernimmt der Connector beim Eintragen aus der Übung; spätere Zeitänderungen der Übung ändern
  vorhandene Personenzeiten nicht. Fahrzeuge (`*_FAHRZ`) und Vergütung werden nicht abgebildet.
- Die MP-FEUER-Datenbank läuft mit Kompatibilitätsgrad 110 (kein `STRING_SPLIT`); der Connector ändert daran nichts.
- `JUG/KIN_STAMM` sind im Bestand leer.
- Erstabgleich-Assistent (Name + Geburtsdatum), Werte-Mappings (`PAR_VORGABE`) und Inventar folgen.
