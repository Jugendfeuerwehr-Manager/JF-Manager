# Feuerwehr: Szenarien, Abläufe und dynamischer Einsatzbericht

Stand: 24.12.2026 · Status: **Vorschlag, noch nicht abgestimmt** · Mockups: <https://claude.ai/artifact/5QrYeDM6hETjyu11x4VWoB> (privat)

Grundlage ist der Branch `poc/mpf-connector`. Die Nummern S1 bis S21 verweisen auf
[usage-scenarios.md](../architecture/usage-scenarios.md). Das Design enthält alle 45 User Stories; hier stehen die
Abläufe, das Datenmodell und die Entscheidungen.

**Entschieden am 22.12.2026:** Am Fahrzeugtablet meldet man sich persönlich an. Ein Einsatz gehört immer einer führenden
Abteilung, andere stellen Kräfte. Mitglieder buchen sich nicht selbst ein, das macht die Fahrzeugführung.

**Entschieden am 24.12.2026:** Kräfte ohne Fahrzeug im Gerätehaus erfasst die Einsatzleitung oder die Funkzentrale im
Gerätehaus. Der Gesamtbericht nennt die Einsatzleitung. Prüfkalender und Übungsdienst nutzen denselben Kalender. Der
MSA-Prüfstand für Masken und Atemschutzgeräte wird im nächsten PoC angebunden.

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

## 2. Was den Ablauf im PoC bremst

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

**Sicherheitsbefund:** `add_person`, `add_vehicle` und `add_equipment` prüfen nur das Recht am Einsatz. Mitglied,
Fahrzeug und Gerät werden über die ID ohne Abteilungsprüfung angenommen, und die Antwort enthält den Namen. Wer Einsätze
einer Abteilung ändern darf, kann so Namen aus anderen Abteilungen abfragen, auch aus der Jugend. Das muss vor der
abteilungsübergreifenden Besatzung geschlossen werden (Abschnitt 6).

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

| Neues Modell in `operations` | Inhalt |
|---|---|
| `ReportTemplate` | Abteilung oder Organisation, Art (Fahrzeug, Gesamt), Stichwörter und Einsatzarten, Entwurf |
| `ReportTemplateVersion` | eingefrorenes Schema, laufende Nummer |
| `ReportTextBlock` | Titel, Text mit Platzhaltern, passende Stichwörter und Einsatzarten |
| `OperationReport` | Einsatz, Art, Fahrzeug (nur Fahrzeugbericht), Vorlagenversion, Antworten, Text, Status, Verfasser |

`OperationPerson` bekommt einen Ort und einen Sitzplatz, `Operation` eine Herkunft (`manual`, `alamos`, `mpf`) mit eindeutigem
Fremdschlüssel.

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
- Die Serienprüfung lehnt „bestanden“ ab, wenn die Prüfart Messwerte verlangt. Diese Stücke werden einzeln erfasst, bis
  es die Serienprüfung mit Messwerten gibt.

### Gemeinsamer Kalender

`components/common/calendar/` enthält Monatswechsel, Monatsraster und Eintrag. Übungsdienst und Werkstatt nutzen beide
diese Komponenten. Der Werkstattkalender zeigt den Monat, Termine lassen sich ziehen oder über den Tag ändern.

### Noch offen

1. **Arbeitspakete** fassen Aufträge zusammen: nach Einsatz beim Rücklauf, sonst nach Prüfart, Artikel und Termin. Für den
   Anfang reicht eine berechnete Gruppierung ohne neue Tabelle.
2. **Prüfkalender** über alle Werkstätten, die man sehen darf, mit Diensten und Feiertagen.
3. **Serienprüfung** am PC mit Messwerten je Stück, am Smartphone ein Stück nach dem anderen per Scan.

Ergebnis, Messwerte und Frist gehen wie bisher an die Prüftabellen von MPF. Pakete und Termine der Werkstatt bleiben im
JF Manager.

### Perspektive: MSA-Prüfstand

Gemeint ist vermutlich der [MSA SmartCHECK](https://de.msasafety.com/Testing-%26-Maintenance/Test-Benches/SmartCHECK/p/000010009400001500).
Laut [Handbuch](https://www.manualslib.de/manual/597410/Msa-Smartcheck.html?page=12) arbeitet er mit der Software
TecBOS.Tech, die Ergebnisse in einer Datenbank speichert. Tabellen und Schnittstelle sind noch unbekannt; Datenbank und
Software kommen im nächsten PoC.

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

Am 24.12.2026 gegen den Code geprüft. Die vollständige Liste mit 26 Szenarien steht im Design. Hier stehen die Lücken.

| Bereich | Lücke | Stand im Code | Vorschlag |
|---|---|---|---|
| Einsatz | Zweiter Atemschutzeinsatz oder Fahrzeugwechsel einer Person | `operation_person_unique` erlaubt einen Eintrag je Person und Einsatz | Abschnitte je Person, vor dem Sitzplan umbauen |
| Einsatz | Kräfte anderer Wehren | `OperationPerson.member` ist Pflicht | fremde Einheit mit Stärke, ohne Personalien |
| Einsatz | Einsatzstatistik | Jahresmeldung deckt nur Mitglieder ab | Auswertung nach Art, Stunden, Abteilung |
| Einsatz | Kostenersatz | fehlt | zuerst nur Export |
| Geräte | Fehlendes bei der Beladungskontrolle | nur Text in der Kontrolle | Auftrag anlegen, Fahrzeug als unvollständig zeigen |
| Geräte | Ersatz während der Reparatur | kein Bezug zum Original | Ersatz am Auftrag, Rücktausch vorschlagen |
| Geräte | Rückruf eines Herstellers | nur Filter nach Hersteller und Typ | Stücke sperren und als Paket prüfen |
| Geräte | Füllprotokoll für Atemluftflaschen | nur eigene Werkstatt möglich | Druck, Datum, Person |
| Personal | Bedarf je Funktion, Matrix, Sammelerfassung | fehlt | Abschnitt 9 |
| Personal | Erinnerung an ablaufende Nachweise | Zahl im Dashboard | Nachricht 90 und 30 Tage vorher |
| Personal | Lehrgangsplätze | fehlt | Lehrgang als Dienst mit Voraussetzung und Ergebnis |
| Personal | Führerscheinkontrolle | als ablaufender Nachweis möglich | mit der Klasse am Fahrzeug abgleichen |
| Personal | Unfall im Dienst | fehlt | geschützte Meldung aus Einsatz oder Dienst |

Am dringendsten ist die erste Zeile: Der Sitzplan baut auf `OperationPerson` auf, und ein späterer Umbau beträfe auch den
Atemschutznachweis.

## 9. Qualifikationen

### Was heute bremst

- Die Seite listet Nachweise. Die Frage „Haben wir genug Atemschutzgeräteträger?“ beantwortet sie nicht.
- Ein Lehrgang mit zwölf Teilnehmenden bedeutet zwölf vollständige Formulare.
- „Ohne Nachweis“ zeigt in den Demodaten alle 93 Einträge. Der Filter hilft erst, wenn je Qualifikationstyp feststeht, ob
  ein Dokument nötig ist.
- Für den Atemschutz zählen Lehrgang, Belastungsübung, Unterweisung, ärztliche Eignung und eine Einsatzübung oder ein
  Einsatz. Diese Angaben stehen an verschiedenen Stellen.

### Vorschlag

1. **Einsatzbereitschaft** ist die Startseite: je Funktion Bedarf, einsetzbare Personen und was bis in 90 Tagen abläuft.
   Darunter steht je Person, was fehlt.
2. **Personen und Nachweise** als Matrix. Höhere Qualifikationen zählen über `includes` mit und sind so gekennzeichnet.
3. **Sammelerfassung**: Qualifikation, Datum und Aussteller einmal, dann Personen auswählen oder die Anwesenden eines
   Dienstes übernehmen. Das Ergebnis lässt sich je Person ändern.
4. **Meine Nachweise** am Smartphone: was mir fehlt, der nächste Termin, Nachweis fotografieren. Ein Foto ändert erst
   etwas, wenn die Ausbildung es geprüft hat.

### Umsetzung

- Eine Funktion ist ein Name, ein Bedarf und eine Regel. Regelsprache und Auswertung gibt es in
  `participation/rules.py` und `participation/eligibility.py`, einschließlich `includes`. Neu ist ein Modell für den
  Bedarf je Abteilung.
- Bestätigte Atemschutzeinsätze liefert `operations.services.respiratory_record`. Die Belastungsübung ist ein ablaufender
  Qualifikationstyp.
- Medizinische Nachweise sieht nur, wer das Gesundheitsrecht hat. Ohne das Recht fehlt die Spalte, die Zahl für den
  Atemschutz heißt „vorläufig“, und die Antwort des Servers enthält das Datum nicht. Der Server darf auch nicht über eine
  abweichende Zahl verraten, dass bei jemandem die Eignung fehlt.
- Die Sammelerfassung prüft jede Person einzeln auf Abteilung und Recht und speichert alles oder nichts. Eine
  Teilnehmerliste bleibt am Termin, weil sie die Namen aller enthält.

## 10. Umsetzung in Paketen

| Paket | Inhalt | Voraussetzung |
|---|---|---|
| 1 | Abteilungsprüfung in `add_*`, Selbsteinbuchung entfernen, Rollenvorlagen | keine |
| 2 | Einsätze aus MPF lesen | Schema und Codes geprüft |
| 3 | Mehrere Abschnitte je Person, Ort und Sitzplan, Funkzentrale, abteilungsübergreifende Besatzung, Zeiten und Kilometer | Paket 1 |
| 4 | Vorlagen, Textbausteine, Fahrzeug- und Gesamtbericht | Paket 3 |
| 5 | Offline-Sicherung am Tablet | Paket 4 |
| 6 | Einsätze nach MPF schreiben | Pakete 2 und 4 |
| 7 | Alamos-Abruf | Schnittstelle geklärt |
| 8 | Werkstattfehler, gemeinsamer Kalender | **erledigt** |
| 9 | Arbeitspakete, Kalender über alle Werkstätten, Serienprüfung mit Messwerten | Paket 8 |
| 10 | Sammelerfassung für Qualifikationen | keine |
| 11 | Einsatzbereitschaft, Matrix, Erinnerungen, „Meine Nachweise“ | Paket 10 |
| 12 | MSA-Prüfstand, nur lesend | Paket 8, Datenbank und Software liegen vor |

## 11. Offene Entscheidungen

1. Wer darf Berichtsvorlagen der Organisation veröffentlichen?
2. Welche Schnittstelle gibt Alamos für den Abruf frei?
3. Darf der Sitzplan auf fehlende Atemschutztauglichkeit hinweisen?
4. Wer legt den Bedarf je Funktion fest, und welche Funktionen braucht die Wehr?
5. Ist der Prüfstand der MSA SmartCHECK mit TecBOS.Tech?
6. Schema-Manifest der `EIN_*`-Tabellen aus dem Connector-Repository: wird nachgereicht.
