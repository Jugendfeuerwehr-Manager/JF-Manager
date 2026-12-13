# MPF-Abgleich – Architektur

Stand: 2026-12-13 (PoC). Der JF Manager wird live und in beide Richtungen mit der MPF-Datenbank einer Wehr
abgeglichen. Ziel ist, dass alles, was in MPF gepflegt werden kann, auch im JF Manager gepflegt werden kann – bis zur
Ablösung. Phasen, Feldlisten und Befunde: [Domänen-Doku](../domains/external-sync-mpf.md); Modul Geräte & PSA:
[equipment-module.md](equipment-module.md); Adressbuch, Ehrungen, Einsätze:
[organisation-modules.md](organisation-modules.md); was Nutzerinnen und Nutzer damit tun und was dabei in MPF passiert:
[usage-scenarios.md](usage-scenarios.md).

> Im Code, in Texten und Dateinamen heißt das Fremdsystem nur **MPF**. Werte, die das System selbst vorgibt
> (Datenbank- und Dienstname, Präfix der Dokumentverweise), stehen ausschließlich in der installierten Konfiguration
> oder werden aus den Daten gelernt.

## Bausteine

```mermaid
flowchart LR
    subgraph Wehr["Rechner der Wehr"]
        MPFDB[(MPF-Datenbank\nSQL Server)]
        ZDA[(Dokumentablage\nNetzdaten/ZDA)]
        SVC["MpfConnector\n(Windows-Dienst, .NET)"]
        STATE[(state.db\nBindungen, Basis-Stände,\nEingang, Konflikte, Protokoll)]
        UI[Config-UI]
        SVC --- STATE
        UI -- Named Pipe --- SVC
        SVC -- "lesen/schreiben\n(eigenes Handzeichen)" --- MPFDB
        SVC --- ZDA
    end
    subgraph Server["JF Manager"]
        GW["Gateway /ws/connector/\n(ASGI, mTLS)"]
        API[REST-API + Django]
        OUT[(SyncOutboxEvent)]
        IN[(ConnectorInbox)]
        DB[(Datenbank)]
        API --> DB
        DB -- Signale --> OUT
        GW --- OUT
        GW --- IN
        GW --> DB
    end
    SVC == "WSS ausgehend,\nGerätezertifikat" ==> GW
```

- **Connector** (Repo `MpfConnector`): Windows-Dienst bei der Wehr. Er liest MPF per Abfrage (alle 5 s billige
  Änderungsanzeiger, alle 10 min Vollabgleich), trifft die **Merge-Entscheidung** und schreibt nach MPF. Er verbindet
  sich **ausgehend** – bei der Wehr muss kein Port offen sein.
- **Gateway**: ASGI-Endpunkt `/ws/connector/` mit gegenseitiger TLS-Prüfung. Er wendet Anfragen des Connectors
  idempotent an und liefert Änderungen aus dem JF Manager als Ereignisse.
- **Server-Seite** `backend/external_sync/mpf/`: `signals.py` (Änderungserfassung → Outbox), `consumer.py` (Protokoll),
  `apply.py`/`equipment.py`/`documents.py`/`history.py`/`catalogs.py`/`accounts.py`/`contacts.py`/`awards.py`/`asset_log.py` (Anwenden je Bereich),
  `origin.py` (Echo-Schutz), `enrollment.py`/`pki.py` (Kopplung).

## Ablauf

### MPF → JF Manager

```mermaid
sequenceDiagram
    participant M as MPF-DB
    participant C as Connector
    participant G as Gateway
    participant J as JF Manager
    loop alle 5 s
        C->>M: Änderungen seit letztem Stand (UPDATED/CREATED_TS, SYS_DELETED)
        C->>C: 3-Wege-Abgleich je Feld (Basis, MPF, JFM)
        C->>G: request {msg_id, action, payload}
        G->>J: anwenden unter sync_origin (kein Echo)
        G->>G: Antwort in ConnectorInbox (Idempotenz)
        G-->>C: response {msg_id, ok, data}
        C->>C: Bindung + neue Basis speichern
    end
```

### JF Manager → MPF

```mermaid
sequenceDiagram
    participant J as JF Manager
    participant O as Outbox
    participant G as Gateway
    participant C as Connector
    participant M as MPF-DB
    J->>O: post_save/post_delete → on_commit → Ereignis (seq)
    G->>C: change {seq, object_type, operation, payload}
    C->>C: dauerhaft im lokalen Eingang ablegen
    C-->>G: ack {seq}
    C->>M: schreiben (Transaktion, CONTEXT_INFO = Sync-Benutzer)
    C->>C: Schnappschuss des geschriebenen Stands (kein Echo beim nächsten Lesen)
    C->>G: bind {jfm_id, external_id} bei Neuanlage
```

### Garantien

| Eigenschaft | Umsetzung |
|---|---|
| Nichts geht verloren | Server: Ereignis bleibt in der Outbox, bis der Connector es bestätigt (`ack`). Connector: Ereignis liegt im lokalen Eingang, bis es geschrieben ist; Fehlschläge werden mit Zähler erneut versucht. |
| Genau einmal anwenden | Server: `ConnectorInbox` speichert die Antwort je `msg_id`; eine Wiederholung liefert sie erneut. Connector: `seq` ist Primärschlüssel des Eingangs. |
| Kein Echo | Server: Was unter `sync_origin` angewendet wird, erzeugt kein Ausgangsereignis. Connector: Schnappschuss des selbst geschriebenen Stands in identischer Darstellung; Lesen desselben Stands ist keine Änderung. |
| Konflikte | 3-Wege-Abgleich je Feld gegen die Basis (`MergeEngine`). Nur eine Seite geändert → übernehmen. Beide geändert → Konfliktpolicy: neuester gewinnt (Standard), MPF gewinnt, JFM gewinnt oder „zur Prüfung“ (Konflikt wird gespeichert, Feld bleibt offen). |
| Schema-Änderungen | `SchemaGuard` vergleicht die Live-Struktur mit dem freigegebenen Manifest: bei „inkompatibel“ oder während eines MPF-Updates hält der Connector an; der Server puffert Ereignisse. |
| Geheimnisse | Tank-PIN: im JF Manager verschlüsselt; der Connector fragt sie gezielt ab (`asset_secret`, Lese-Aktion ohne Zwischenspeicher) und hält selbst nur einen Hash. |

### Verbindungsabbruch

Bricht die Verbindung ab, arbeiten beide Seiten weiter: Änderungen im JF Manager sammeln sich in der Outbox,
Änderungen in MPF erkennt der Connector beim nächsten Abfragen über die Zeitstempel bzw. den Vollabgleich. Nach dem
Wiederverbinden (Backoff bis 60 s) sendet der Server alles Unbestätigte erneut, der Connector holt den Stand des
JF Managers und gleicht feldweise ab.

**Umgesetzt und gegen die Kopie getestet (2026-12-09):**

- Verbindungsstatus, Verbindungsprotokoll und Zeiten ohne Verbindung im Admin-Bereich (Verwaltung → MPF-Anbindung;
  `ConnectorSession`, `mpf/conflicts.py`). Bricht eine Verbindung ohne Abmeldung ab, gilt der letzte Kontakt
  (Herzschlag alle 30 s) als Ende.
- Konflikte: Der Connector meldet seine offenen Konflikte (Aktion `conflicts`, bei Änderung sofort, sonst alle 30 s);
  entschieden wird im JF Manager („MPF“ oder „JF Manager“), die Antwort trägt die Entscheidung zurück, der Connector
  schreibt den Wert auf die andere Seite und übernimmt ihn als Basis (`SyncConflict`). Für Personen und
  Erziehungsberechtigte; andere Bereiche folgen.
- Trennungstest (`C:\PoC\scripts\check_disconnect.py`, wiederholbar): Gateway gestoppt, 3 Minuten getrennt; in der Zeit
  im JF Manager und in MPF geändert (je eine Person, ein Stück, dazu dieselbe Person auf beiden Seiten). Nach dem
  Wiederverbinden waren alle Änderungen auf der jeweils anderen Seite, der Ausgang leer, der Konflikt im JF Manager
  sichtbar; die Entscheidung wurde in unter einer Minute nach MPF geschrieben.

## Sicherheit

- Kopplung ohne API-Schlüssel: Einmal-Code (24 h, nur Hash gespeichert) → Connector schickt CSR → Server signiert mit
  eigener CA → `ConnectorDevice`. Das Zertifikat gilt nur am Gateway; gesperrte Geräte werden sofort abgewiesen.
- Der Connector meldet sich nie an der REST-API an und liest keine Passwörter aus MPF (`BEN_PASSWORT*`, `BEN_KONTO`
  sind von der Spaltenliste ausgeschlossen, Test im Connector).
- Übernommene MPF-Rechte sind nur **Vorschläge**; wirksam erst nach Freigabe im JF Manager, nie Superuser.
- Schreibvorgänge in MPF tragen das Handzeichen des Sync-Benutzers (bzw. der verknüpften prüfenden Person).
- PoC-Sperre: Datenbank und Dokumentpfad müssen auf `_poc` enden.
- Modul-Schalter „MPF-Anbindung“: ausgeschaltet nimmt das Gateway keine Verbindung an.

## Unterstützte MPF-Funktionen (Stand 2026-12-13)

Legende: ↔ beidseitig pflegbar · → nur aus MPF übernommen · – noch nicht

| Bereich | MPF-Tabellen | Stand | Offen |
|---|---|---|---|
| Abteilungen je Personenart | `ABT_STAMM` × `PER/JUG/KIN` | ↔ (Auto-Modus legt an; im JFM angelegt/umbenannt → MPF) | Einheiten |
| Personen, Erziehungsberechtigte | `PER/JUG/KIN_STAMM` | ↔ | – |
| Funktionen | `*_FUNKTIONEN` | ↔ | – |
| Tauglichkeit | `PER_*_TAUGLICH` | → | – |
| Werdegang (Dienstgrad, Ehrung …) | `<P>_HIST` | ↔ | – |
| Lehrgänge, Prüfungen/Untersuchungen, Leistungsabzeichen | `PER_LEHRG`, `PER_PRUEF`, `PER_WETTK` | ↔ | – |
| Nachweisarten (Kataloge) | `PAR_LEHRG`, `PAR_WETTK`, `PAR_PRUEF` (PER) | ↔ (Kürzel wird erzeugt; Umbenennen ohne Kürzel benennt die Personen-Einträge mit um; Löschen nur ungenutzt) | Kürzel im JFM pflegbar? |
| Personendokumente | `<P>_DOKU`, `SYS_DMS*`, ZDA | ↔ (neue Fassung = neue Revision; frühere MPF-Revisionen als Versionen) | – |
| Übungen und Anwesenheit | `UPE/UJU/UKI_*` | ↔ | Fahrzeuge, Vergütung |
| Benutzer und Rechte | `BEN_*` | → (Vorschlag + Freigabe); Ablösung je Modul: führende Module in MPF auf „nur lesen“ (`BEN_RECHT`, umkehrbar) | Benutzer/Rollen aus dem JFM nach MPF schreiben |
| Geräte und PSA, Fahrzeuge, Medizinprodukte | `<G>_STAMM` inkl. `GMP_STAMM` | ↔ (inkl. Anlegen, Aussondern, Fahrzeugdaten, Tank-PIN, Standort, Medizinprodukt-Angaben, Hersteller/Lieferant aus dem Adressbuch) | – |
| Zuteilung inkl. Ausrüstungsliste | `<G>_ZUTEIL_*`, `<G>_HIST`, `<P>_AUSR` | ↔ | – |
| Prüfungen mit Messwerten | `<G>_PRUEF`, `_WERTE_L2` | ↔ | – |
| Reinigung | `KLD_REIN` | → | Rückschreiben |
| Reparatur | `<G>_REPA` (alle Gruppen) | ↔ (Erfassen im JFM, erledigt = OK 1) | Kosten, Auftragsdaten |
| Standort / Lagerplatz | `<G>_STANDORT` (Text) | ↔ (Lagerplatz = Lagerort der Inventarverwaltung; Text aus MPF wird verknüpft) | – |
| Gerätedokumente | `<G>_DOKU` | ↔ | – |
| Prüfarten mit Prüfvorlage | `PAR_PRUEF`, `PAR_PRUEF_WERTE_L2` | ↔ | – |
| Auswahllisten | `PAR_VORGABE` | ↔ | – |
| Zuteilungsprotokoll | `<G>_PROTO` | ↔ (lesen; Ausgabe/Rücknahme im JFM schreibt Zeilen wie der Client) | – |
| Fahrzeug-Beladeliste | `FZG_AUSR` | ↔ (Verladen im JFM pflegt die Zeile inkl. Laderaum) | – |
| Fahrtenbuch, Tankbuch, Mängel, Betriebsstunden | `FZG_FAHRT/TANK/MANGEL/BETRIEB` | ↔ | – |
| Adressen, Lieferanten | `ADR_STAMM`/`ADR_ANSPR`, `LIF_STAMM`/`LIF_ANSPR` | ↔ (Löschen im JFM = Archivieren in MPF; Verwendung `*_VERK` nur Anzeige) | Verwendung pflegen |
| Ehrungen/Beförderungen mit Regeln | `PAR_EHR*`, `PAR_BEFOERD*` | ↔ Regeln (inkl. Bedingungen Ehrung/Einheit); Vorschlagsliste im JFM, Eintragen → `PER_HIST` | – |
| Fristen-Vorwarnzeiten, Mehrfachwert-Index | `BEN_TERMIN`, `SYS_MEMO` | – (`SYS_MEMO` ist ein Suchindex, keine Notizen) | Vorwarnzeiten je Benutzer |
| Orte | `PAR_ORT` | ↔ (PLZ-Vorschlag im Adressbuch) | – |
| Einsätze, Einweisungen | `EIN_*`, `EIW_*` | im JFM vollständig (Phase K); Einweisungen → `EIW_*` | Einsätze nach `EIN_*` (Codes am Client bestimmen) |
