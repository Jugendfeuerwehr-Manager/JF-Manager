# Feuerwehr: Szenarien, Abläufe und dynamischer Einsatzbericht

Stand: 24.12.2026 · Status: **umgesetzt bis auf MPF, Alamos und Prüfstand (Abschnitt 10)** · Mockups: <https://claude.ai/artifact/5QrYeDM6hETjyu11x4VWoB> (privat)

Grundlage ist der Branch `poc/mpf-connector`. Die Nummern S1 bis S21 verweisen auf
[usage-scenarios.md](../architecture/usage-scenarios.md). Das Design enthält alle 45 User Stories; hier stehen die
Abläufe, das Datenmodell und die Entscheidungen.

**Entschieden am 22.12.2026:** Am Fahrzeugtablet meldet man sich persönlich an. Ein Einsatz gehört immer einer führenden
Abteilung, andere stellen Kräfte. Mitglieder buchen sich nicht selbst ein, das macht die Fahrzeugführung.

**Entschieden am 24.12.2026:** Kräfte ohne Fahrzeug im Gerätehaus erfasst die Einsatzleitung oder die Funkzentrale im
Gerätehaus. Der Gesamtbericht nennt die Einsatzleitung. Prüfkalender und Übungsdienst nutzen denselben Kalender. Der
Prüfstand für Masken und Atemschutzgeräte wird im nächsten PoC angebunden; die Software heißt Tech2. Den Bedarf je
Funktion legen Einsatzleitung oder Zugführung fest.

**Alle Feuerwehr-Module sind ab Werk aus** und werden nur bei Bedarf eingeschaltet, siehe
[organisation-modules.md](../architecture/organisation-modules.md#ein--und-ausschalten).

## 1. Rollen und Nutzungskontext

Jede Rolle hat ein Hauptgerät, auf dem ihre Aufgabe vollständig gehen muss.

| Rolle | Hauptgerät | Aufgabe | PoC |
|---|---|---|---|
| Einsatzkraft | Smartphone | Unterweisung bestätigen, eigene Einsätze und Atemschutzzeiten ansehen | S6 |
| Fahrzeugführung | Tablet im Fahrzeug | Besatzung, Atemschutz, Zeiten, Geräte, Fahrzeugbericht | fehlt |
| Einsatzleitung | PC | Gesamtbericht, Atemschutz bestätigen, abschließen | S7, S8 |
| Funkzentrale | PC im Gerätehaus | Tagebuch, Kräfte im Gerätehaus | fehlt |
| Maschinist | Tablet | Kilometer, Tanken, Mangel | S14 |
| Gerätewart | Smartphone, PC für Planung | Prüfen, Mangel, Verladen, Prüfberichte | S9 bis S13, S15 |
| Ausbildung und Jugend | Smartphone, PC für Planung | Anwesenheit, Lehrgänge, Unterweisungen | S1, S2, S5, S6 |
| Wehrführung | PC | Ehrungen, Beförderungen, Statistik | S3, S4 |
| Verwaltung | PC | Berichtsvorlagen, Adressbuch, Rechte, MPF | S16 bis S21 |

Vorgaben je Gerät:

- **Tablet:** Tippflächen ab 64 px, Nachtansicht, ein Thema je Schritt, Zahlen über Plus und Minus. Eingaben werden
  zuerst auf dem Gerät gesichert und bei Netz übertragen.
- **Smartphone:** einhändig, Hauptaktion unten, Kamera-Scan statt Tippen.
- **PC:** Fragen, Textbausteine und Berichtstext gleichzeitig sichtbar, vollständig mit der Tastatur bedienbar.

## 2. Was den Ablauf im PoC bremste

Stand vor der Umsetzung. Alle Punkte außer dem letzten sind behoben.

| Befund | Stelle |
|---|---|
| Der PoC setzt auf Selbsteinbuchung. Sie entfällt, ihre Atemschutzfelder gehen in den Fahrzeugbericht. | `CheckInView.vue`, `check_in`, `open_for_me` |
| Die Fahrzeugauswahl beim Einbuchen bleibt ohne Geräterecht leer. | `CheckInView.vue`, `load` |
| Statuszeiten und Kilometer sind im Modell, aber in keiner Maske. | `OperationVehicle`, `OperationsView.vue` |
| Alle Einsatzarten haben dieselben 12 Felder und ein leeres Berichtsfeld. | `OperationsView.vue` |
| Ein Fahrzeugbericht fehlt. | `Operation.report` |
| „Einsatz abschließen“ bestätigt offene Atemschutzeinträge gesammelt. | `OperationsView.vue`, `finalize` |
| Es gibt keine Rollenvorlage mit `operations`-Rechten. | `departments/role_catalog.py` |
| Das MPF-Modul Termine (`TER`) hat keine Entsprechung. | `external_sync/mpf/rights_map.py` |

**Sicherheitsbefund (behoben):** `add_person`, `add_vehicle` und `add_equipment` prüften nur das Recht am Einsatz. Mitglied,
Fahrzeug und Gerät wurden über die ID ohne Abteilungsprüfung angenommen, und die Antwort enthielt den Namen. Wer Einsätze
einer Abteilung ändern durfte, konnte so Namen aus anderen Abteilungen abfragen, auch aus der Jugend. Behoben in
`operations/access.py`: Was dort nicht vorkommt, behandelt die API wie eine unbekannte ID.

## 3. Ablauf vom Alarm bis zum Archiv

1. Alamos meldet Stichwort, Adresse und Fahrzeuge. Der JF Manager legt den Einsatz und je Fahrzeug einen
   Berichtsentwurf an. Ohne Alamos legt eine Person den Einsatz wie bisher von Hand an.
2. Die Fahrzeugführung meldet sich mit ihrem eigenen Konto am Tablet an und besetzt den Sitzplan.
3. Statusmeldungen füllen Ausgerückt (3), An (4), Ab (1) und Eingerückt (2). Status 1 und 2 zählen nur nach Status 4.
4. Die Fahrzeugführung trägt den Atemschutz ein, beantwortet die Fragen zum Stichwort und sendet den Fahrzeugbericht ab.
5. Die Einsatzleitung oder die Funkzentrale trägt ein, wer im Gerätehaus geblieben ist (Funkzentrale, Bereitschaft).
6. Die Einsatzleitung sieht fehlende Fahrzeugberichte, ergänzt den Gesamtbericht und bestätigt jeden Atemschutzeintrag.
7. Der Abschluss sperrt den Bericht, stellt benutzte Geräte auf die Prüfliste und überträgt die Kernfelder nach MPF.

Fehlt ein Fahrzeugbericht, bleibt der Abschluss möglich. Der Bericht lässt sich mit Begründung nachreichen.

Die Funkzentrale bekommt eine eigene Rollenvorlage: Einsätze der Abteilung ansehen und ändern, ohne
`operations.finalize_operation`. `OperationPerson` erlaubt schon heute Kräfte ohne Fahrzeug. Damit sie nicht wie ein
vergessener Eintrag aussehen, braucht der Eintrag einen Ort (Fahrzeug, Gerätehaus, Funkzentrale). Die Einsatzleitung steht
im PoC als freier Text in `Operation.leader`. Vorschlag: Verweis auf ein Mitglied, der Text bleibt für MPF und für
Einsatzleitungen anderer Wehren.

## 4. Dynamischer Einsatzbericht

Der Baukasten der Aufnahmeformulare (`admissions`) liefert das Muster: Seiten, Abschnitte und Elemente als JSON,
Zielfelder über einen Katalog, `visible_if`, Textbausteine und beim Veröffentlichen eingefrorene Versionen. Seine Prüfung
ist auf Mitglieder zugeschnitten (Pflicht: Vor- und Nachname, Ziel am Mitglied). Vorschlag: Struktur- und
Sichtbarkeitsprüfung in ein gemeinsames Modul ziehen, Katalog und Fachregeln je App behalten.

| Modell in `operations` | Inhalt |
|---|---|
| `ReportTemplate` | Abteilung oder Organisation, Art (Fahrzeug, Gesamt), Stichwörter und Einsatzarten, Entwurf |
| `ReportTemplateVersion` | eingefrorenes Schema, laufende Nummer |
| `ReportTextBlock` | Titel, Text mit Platzhaltern, passende Stichwörter und Einsatzarten |
| `OperationReport` | Einsatz, Art, Fahrzeug (nur Fahrzeugbericht), Vorlagenversion, Antworten, Text, Status, Verfasser |
| `OperationUnit` | Einheit einer anderen Wehr mit Stärke, ohne Personalien |

`OperationPerson` ist ein Abschnitt mit Ort und Sitzplatz; eine Person kann mehrere haben.

**Auswahl der Vorlage:** exaktes Stichwort, dann Einsatzart, dann „Allgemein“. Eine Vorlage der Abteilung geht der
Organisationsvorlage vor. Wechselt die Einsatzart, bleiben Antworten der alten Vorlage gespeichert.

**Textbausteine:** Platzhalter für Ort, Zeiten, Fahrzeuge und Antworten setzt der JF Manager beim Einfügen ein. Danach ist
es normaler Text. „Neu aufbauen“ ersetzt eigenen Text nur mit der Möglichkeit, es rückgängig zu machen.

## 5. MPF und Alamos

### MPF

Das Schema der `EIN_*`-Tabellen liegt nicht in diesem Repository. Die Zuordnung stammt aus
[organisation-modules.md](../architecture/organisation-modules.md) und muss gegen das Manifest im Connector-Repository
geprüft werden.

- **Schreiben:** Felder mit MPF-Spalte gehen in diese Spalte. Übrige Antworten und die Fahrzeugberichte stehen als lesbare
  Sätze im Berichtstext. Zu lange Werte werden in der Spalte gekürzt und im Bericht ausgeschrieben.
- **Lesen:** Bestehende Einsätze werden mit Herkunft `mpf` und dem Schlüssel der MPF-Zeile geladen. Unbekannte Codes bleiben
  im Original erhalten. Angezeigt werden sie mit der Vorlage „MPF-Bestand“ ohne Pflichtfragen.
- **Reihenfolge:** erst lesen, dann schreiben. Das Lesen verändert MPF nicht und zeigt, welche Codes die Wehr benutzt.

Der erzeugte Teil des Berichtstextes braucht eine feste Markierung. Sonst käme er beim Rückabgleich als neue Änderung an.

### Alamos FE2

Auswertung des lokalen `fe2_sdk` (aus der FE2-Manager-App abgeleitet, keine zugesagte Schnittstelle):

| Angabe | Quelle | Verfügbar |
|---|---|---|
| Stichwort, Adresse, Koordinaten, Alarmzeit | `Emergency`, `alarms` | ja |
| Fahrzeuge | `Emergency.vehicles` | ja, `vehicleId` einmal je Fahrzeug verknüpfen |
| Statuszeiten | `protocol`, `/vehicles/{id}/status` | ja |
| Stärke und Zahl der Atemschutzgeräteträger | `VehicleStrength` | nur Zahlen |
| Wer kommt | `AlarmFeedback` | Zu- und Absagen mit Namen |
| Wer sitzt auf welchem Fahrzeug | keine Quelle gefunden | nein |

Die Namen der Besatzung trägt deshalb die Fahrzeugführung im Sitzplan ein. Zusagen aus Alamos können die Personenauswahl
vorsortieren. Der Abruf läuft im RQ-Worker, die Zugangsdaten liegen verschlüsselt.

## 6. Besatzung aus allen Abteilungen

Die Trennung der Abteilungen bleibt bestehen. Vorgeschlagen ist ein eigener, enger Zugang:

- Eine Einstellung der Organisation schaltet die abteilungsübergreifende Besatzung ein. Standard ist aus.
- Ein eigener Endpunkt am Einsatz liefert nur ID, Name und Abteilung aktiver Mitglieder von Einsatzabteilungen. Jugend- und
  Kinderabteilungen sind ausgeschlossen.
- `add_person` nimmt nur Mitglieder an, die dieser Endpunkt für den Einsatz liefern würde.
- Die Atemschutztauglichkeit ist ein Gesundheitsdatum. Der Sitzplan zeigt sie nicht an; ob ein neutraler Hinweis zulässig
  ist, muss entschieden werden.
- Tests: anonym, ohne Recht, fremde Abteilung, Einstellung aus, berechtigter Fall.

### Persönliche Anmeldung am Tablet

- Es bleibt bei Cookie-Sitzung, CSRF, MFA und Passkey. Ein Gerätekonto gibt es nicht.
- Das Tablet merkt sich nur sein Fahrzeug. Daraus entstehen keine Rechte.
- Anmelden geht nur mit Netz. Wer angemeldet ist, schreibt ohne Netz weiter.
- Der Entwurf hängt am Fahrzeugbericht. Beim Wechsel der Fahrzeugführung meldet sich die nächste Person an und übernimmt
  ihn; jede Änderung trägt den Namen des Kontos. Ungesendete Eingaben müssen vor dem Abmelden übertragen sein.
- Nach dem Absenden meldet sich das Tablet ab und löscht die lokale Kopie.

## 7. Werkstatt und Prüfungen

### Behobene Fehler

Gefunden am 22.12.2026 in einer Wegwerf-Demo, behoben am 24.12.2026 mit Tests in `test_workshop_release.py` und
`test_inspect.py`.

| Fehler | Verhalten jetzt |
|---|---|
| Ein vorgezogener Termin landete ungeprüft in „Fertig“. | `WorkOrder.due_date` ist die Frist, `planned_for` der frei wählbare Termin. Erledigt ist der Auftrag erst mit einer bestandenen Prüfung. |
| „Bestanden“ ging ohne Prüfpunkte und mit Werten außerhalb des Solls. | Der Server lehnt beides ab und nennt den Prüfpunkt. Ein Prüfbericht ersetzt fehlende, aber keine falschen Werte. |
| Eine zweite fällige Prüfung am selben Stück fehlte. | Ein offener Auftrag je Stück und Prüfart. |
| Die letzte Station setzte ein defektes Stück ohne Prüfung auf einsatzbereit. | „Fertig“ verlangt eine bestandene Prüfung oder eine Reparatur. |

Bei der Arbeit kamen zwei weitere Fehler dazu, beide behoben: Eine Mangelmeldung ging verloren, wenn schon ein
Prüfauftrag offen war. Der Vermerk „Nach Einsatz prüfen“ ließ sich nie erledigen.

Das ändert sich in der Bedienung:

- Der Rücklauf nach einem Einsatz ist ein eigener Auftrag neben einem offenen Prüfauftrag.
- Eine Reinigung oder ein Stationswechsel hebt „defekt“ nicht auf.
- Die Serienprüfung verlangt je Stück die Messwerte der Prüfart. Ohne sie lehnt der Server „bestanden“ ab.

### Gemeinsamer Kalender

`components/common/calendar/` enthält Monatswechsel, Monatsraster und Eintrag. Übungsdienst und Werkstatt nutzen beide
diese Komponenten. Der Werkstattkalender zeigt den Monat, Termine lassen sich ziehen oder über den Tag ändern.

### Pakete, Prüfkalender und Serienprüfung

Umgesetzt am 24.12.2026.

1. **Arbeitspakete** fassen Aufträge zusammen: nach Einsatz beim Rücklauf, sonst nach Prüfart, Artikel und Termin. Die
   Gruppierung wird berechnet, eine eigene Tabelle gibt es nicht.
2. **Prüfkalender** über alle Werkstätten, die man sehen darf, mit Diensten und Feiertagen.
3. **Serienprüfung** am PC mit Messwerten je Stück, am Smartphone ein Stück nach dem anderen per Scan.

Ergebnis, Messwerte und Frist gehen wie bisher an die Prüftabellen von MPF. Pakete und Termine der Werkstatt bleiben im
JF Manager.

### Perspektive: Prüfstand mit Tech2

Gemeint ist vermutlich der [MSA SmartCHECK](https://de.msasafety.com/Testing-%26-Maintenance/Test-Benches/SmartCHECK/p/000010009400001500).
Die Software heißt bei uns Tech2. Tabellen und Schnittstelle sind noch unbekannt; Datenbank und Software kommen im
nächsten PoC.

Vorschlag nach dem Muster des MPF-Connectors:

- Ein Dienst im lokalen Netz liest neue Ergebnisse und sendet sie an den JF Manager. Er schreibt nichts in die
  Prüfdatenbank. Der Zugang nutzt den vorhandenen Weg der Connectoren. Ein neuer Maschinenzugang bräuchte eine eigene ADR.
- `SyncJob.Provider` bekommt einen Eintrag für den Prüfstand, `SyncBinding` verknüpft Stück und Prüfung mit dem fremden
  Schlüssel. So entsteht keine Prüfung doppelt.
- Die Zuordnung läuft über Barcode, dann Seriennummer. Unbekannte Nummern warten auf eine Entscheidung.
- Prüfprogramme werden einmal einer Prüfart zugeordnet. Für die Freigabe gelten dieselben Regeln wie bei Prüfungen von
  Hand, über denselben Service.

Vorher zu klären: Darf ein zweites Programm lesen, oder gibt es einen Export? Schreibt der Prüfstand heute schon nach MPF?
Dann muss feststehen, welcher Weg führt.

## 8. Lückenprüfung

Am 24.12.2026 gegen den Code geprüft und danach umgesetzt. Die vollständige Liste mit 26 Szenarien steht im Design.

| Bereich | Lücke | Umsetzung |
|---|---|---|
| Einsatz | Zweiter Atemschutzeinsatz oder Fahrzeugwechsel | mehrere Abschnitte je Person, gezählt wird je Person |
| Einsatz | Kräfte anderer Wehren | `OperationUnit` mit Stärke, ohne Personalien |
| Einsatz | Einsatzstatistik | `/einsaetze/auswertung` |
| Einsatz | Kostenersatz | Export am Einsatz, keine Rechnung |
| Geräte | Fehlendes bei der Beladungskontrolle | `MissingItem` mit Auftrag, Fahrzeug gilt als unvollständig |
| Geräte | Ersatz während der Reparatur | Ersatz am Auftrag, Rücktausch wird vorgeschlagen |
| Geräte | Rückruf eines Herstellers | Stücke sperren und als ein Paket einplanen |
| Geräte | Füllprotokoll für Atemluftflaschen | `CylinderFill`; fällt die Sichtprüfung durch, wird die Flasche gesperrt |
| Personal | Bedarf je Funktion, Matrix, Sammelerfassung | Abschnitt 9 |
| Personal | Erinnerung an ablaufende Nachweise | Nachricht 90 und 30 Tage vorher |
| Personal | Lehrgangsplätze | Dienst mit Plätzen und Voraussetzungen, `awards_type` nennt das Ergebnis |
| Personal | Führerscheinkontrolle | Klassen am Qualifikationstyp, Hinweis im Sitzplan |
| Personal | Unfall im Dienst | App `accidents`, siehe unten |

**Führerschein:** Der Sitzplan vergleicht die Fahrzeugklasse mit den Klassen der gültigen Nachweise und schreibt „ohne
Nachweis Klasse C“ an die Person. Das ist ein Hinweis und sperrt nichts.

**Unfallmeldung:** Name, Hergang, Verletzung, Erste Hilfe, Behandlung und Zeugen liegen verschlüsselt. Melden und Lesen
sind getrennte Rechte: Wer im Einsatz führt, darf melden; lesen darf nur, wer das Leserecht hat, ab Werk die Rolle
„Unfallmeldungen“. Jedes Öffnen wird protokolliert, die Aufgabe im Eingang nennt keinen Namen. Abgeschlossene Meldungen
werden fünf Jahre nach dem Unfall gelöscht. Rollen der Jugendfeuerwehr haben das Melderecht ab Werk nicht, die
Organisation kann es vergeben.

## 9. Qualifikationen

### Was vorher bremste

- Die Seite listet Nachweise. Die Frage „Haben wir genug Atemschutzgeräteträger?“ beantwortet sie nicht.
- Ein Lehrgang mit zwölf Teilnehmenden bedeutet zwölf vollständige Formulare.
- „Ohne Nachweis“ zeigt in den Demodaten alle 93 Einträge. Der Filter hilft erst, wenn je Qualifikationstyp feststeht, ob
  ein Dokument nötig ist.
- Für den Atemschutz zählen Lehrgang, Belastungsübung, Unterweisung, ärztliche Eignung und eine Einsatzübung oder ein
  Einsatz. Diese Angaben stehen an verschiedenen Stellen.

### Oberfläche

1. **Einsatzbereitschaft** ist die Startseite: je Funktion Bedarf, einsetzbare Personen und was bis in 90 Tagen abläuft.
   Darunter steht je Person, was fehlt.
2. **Personen und Nachweise** als Matrix. Höhere Qualifikationen zählen über `includes` mit und sind so gekennzeichnet.
3. **Sammelerfassung**: Qualifikation, Datum und Aussteller einmal, dann Personen auswählen oder die Anwesenden eines
   Dienstes übernehmen. Das Ergebnis lässt sich je Person ändern.
4. **Meine Nachweise** am Smartphone: was mir fehlt, der nächste Termin, Nachweis fotografieren. Ein Foto ändert erst
   etwas, wenn die Ausbildung es geprüft hat.

### Umsetzung

- Eine Funktion ist ein Name, ein Bedarf und eine Liste nötiger Qualifikationstypen (`FunctionRequirement`). Einsetzbar
  ist, wer alle gültig hat; `includes` zählt mit. Den Bedarf ändert, wer `qualifications.manage_functionrequirement` hat:
  Einsatzleitung und Zugführung.
- Die Belastungsübung ist ein ablaufender Qualifikationstyp. Eine Einsatzübung oder ein Atemschutzeinsatz ist noch keine
  eigene Bedingung; bestätigte Einsätze liefert `operations.services.respiratory_record`.
- Medizinische Nachweise sieht nur, wer das Gesundheitsrecht hat. Ohne das Recht fehlt die Spalte, die Zahl für den
  Atemschutz heißt „vorläufig“, und die Antwort des Servers enthält das Datum nicht. Der Server darf auch nicht über eine
  abweichende Zahl verraten, dass bei jemandem die Eignung fehlt.
- Die Sammelerfassung prüft jede Person einzeln auf Abteilung und Recht und speichert alles oder nichts. Eine
  Teilnehmerliste bleibt am Termin, weil sie die Namen aller enthält.

## 10. Umsetzung in Paketen

| Paket | Inhalt | Stand |
|---|---|---|
| 1 | Abteilungsprüfung in `add_*`, Selbsteinbuchung entfernt, Rollenvorlagen | umgesetzt |
| 2 | Einsätze aus MPF lesen | blockiert: Schema und Codes der `EIN_*`-Tabellen fehlen |
| 3 | Abschnitte je Person, Ort und Sitzplan, Funkzentrale, abteilungsübergreifende Besatzung, Zeiten, Kilometer | umgesetzt |
| 4 | Vorlagen, Textbausteine, Fahrzeug- und Gesamtbericht | umgesetzt |
| 5 | Offline-Sicherung am Tablet | umgesetzt, mit Grenze (siehe unten) |
| 6 | Einsätze nach MPF schreiben | blockiert durch Paket 2 |
| 7 | Alamos-Abruf | blockiert: Schnittstelle nicht geklärt |
| 8 | Werkstattfehler, gemeinsamer Kalender | umgesetzt |
| 9 | Arbeitspakete, Kalender über alle Werkstätten, Serienprüfung mit Messwerten | umgesetzt |
| 10 | Sammelerfassung für Qualifikationen | umgesetzt |
| 11 | Einsatzbereitschaft, Matrix, Erinnerungen, „Meine Nachweise“ | umgesetzt |
| 12 | Prüfstand mit Tech2, nur lesend | nächster PoC |

**Offline:** Der Entwurf am Tablet übersteht einen Verbindungsabbruch und ein Neuladen. Die Seite selbst lädt ohne Netz
nicht neu.

**Noch nicht gebaut:** den nächsten Termin aus „Meine Nachweise“ vormerken und eine Teilnehmerliste für alle Nachweise
eines Lehrgangs hochladen.

## 11. Offene Entscheidungen

Entschieden am 27.12.2026:

- Einsatzdaten bleiben mindestens zehn Jahre. Verlässt jemand die Wehr und wird anonymisiert, geht der Name an den
  Einsatzbericht über; erst nach der Frist wird daraus „Ehemaliges Mitglied N“.
- Der Sitzplan weist auf fehlende Nachweise für Atemschutz hin („Atemschutz prüfen“), nennt keinen Grund und sperrt nichts.
- Jedes Fahrzeug kann einen eigenen Sitzplan bekommen. Vorlagen gibt es für Gruppe, Staffel, Trupp und MTW.
- Teilnehmende bekommen eine Einsatzbestätigung für den Arbeitgeber, als PDF per E-Mail oder als Word-Datei zum
  Unterschreiben.

Offen:

1. Wer darf Berichtsvorlagen der Organisation veröffentlichen? Heute braucht es das Vorlagenrecht und den Zugriff auf
   alle Abteilungen; die Rolle Einsatzleitung reicht nur für die eigene Abteilung.
2. Welche Schnittstelle gibt Alamos für den Abruf frei?
3. Welche Funktionen braucht die Wehr, und mit welchem Bedarf? Die Werte in der Demo sind erfunden.
4. Tech2: Dürfen wir die Datenbank lesen, oder gibt es einen Export?
5. Schema-Manifest der `EIN_*`-Tabellen aus dem Connector-Repository: wird nachgereicht.
