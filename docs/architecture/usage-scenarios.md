# Nutzungsszenarien

Stand: 2026-12-13 (PoC, Parallelbetrieb mit MPF). Jedes Szenario nennt, **wer** etwas tut, **wie** es im JF Manager
abläuft und **was in MPF passiert**. Die Szenarien sind zugleich die Abnahmefälle der Ablösung: Was hier steht, muss
ohne MPF-Client gehen. Technische Details: [Geräte & PSA](equipment-module.md),
[Adressbuch, Ehrungen, Einsätze](organisation-modules.md), [MPF-Abgleich](mpf-sync.md).

Grundsatz im Parallelbetrieb: Beide Seiten bleiben voll nutzbar. Was in einer Seite geändert wird, steht in der
Regel nach Sekunden in der anderen (Connector fragt alle 5 s, Vollabgleich alle 10 min). Ändern beide Seiten dasselbe
Feld, entscheidet die Konfliktregel; offene Konflikte sieht die Verwaltung unter *Verwaltung → MPF-Anbindung*.

## Mitglieder und Werdegang

### S1 – Neues Mitglied in der Jugendfeuerwehr
- **Wer:** Jugendwart (Recht *Mitglieder anlegen* in der Jugendabteilung).
- **Ablauf:** Aufnahmeantrag annehmen oder *Mitglieder → Neu*; Eltern verknüpfen.
- **MPF:** Person in `JUG_STAMM` mit Erziehungsberechtigten; Abteilung = verknüpfte MPF-Abteilung.

### S2 – Lehrgang oder Leistungsabzeichen nachtragen
- **Wer:** Ausbildungsleitung. **Ablauf:** am Mitglied *Qualifikationen → Hinzufügen*, Nachweis-PDF anhängen.
- **MPF:** `PER_LEHRG`/`PER_WETTK` bzw. `PER_PRUEF`; das PDF liegt als Dokument (`<P>_DOKU`, Ablage ZDA) am Datensatz.
  Medizinische Nachweise (G26) sieht im JF Manager nur, wer das Gesundheitsrecht hat.

### S3 – Ehrungen für die Jahreshauptversammlung vorbereiten
- **Wer:** Wehrführung bzw. Schriftführung (Werdegang sehen/eintragen).
- **Ablauf:** *Mitglieder → Ehrungen & Beförderungen*, Jahr wählen. Die Liste zeigt „fällig“ und „im Folgejahr“ mit den
  Prüfpunkten (z. B. „30 von 10 Dienstjahren“, „hat Ehrung Bronze“, „nicht in Einheit Spielmannszug“). Mitglieder, bei
  denen Eintrittsdatum oder Geburtstag fehlt, werden gezählt – diese Daten zuerst nachtragen. Nach der Versammlung je
  Zeile *Ehrung eintragen*.
- **MPF:** Regeln kommen aus den MPF-Parametern Ehrungen/Beförderungen; die eingetragene Ehrung steht als Werdegang
  „Ehrung“ in `PER_HIST`.

### S4 – Beförderung nach dem Truppmannlehrgang
- **Wer:** Wehrführung. **Ablauf:** In der Liste erscheint die Anwärterin, sobald Alter und Lehrgang passen;
  *Befördern* setzt den neuen Dienstgrad und beendet den bisherigen Werdegang-Eintrag.
- **MPF:** Dienstgrad der Person und zwei Werdegang-Zeilen (alter Dienstgrad mit Ende, neuer mit Beginn).

## Dienstbetrieb

### S5 – Übungsabend mit Anwesenheit
- **Wer:** Jugendwart. **Ablauf:** *Dienstbuch → Dienst*, Anwesende abhaken (auch am Handy), Betreuer eintragen.
- **MPF:** `UJU_STAMM`/`UJU_JUG`/`UJU_AUSB` (Jugend) bzw. `UPE_*` (Einsatzabteilung) mit Zeiten.

### S6 – Unterweisung „Motorsäge“ mit jährlicher Wiederholung
- **Wer:** Gerätewart als Leitung. **Ablauf:** *Einweisungen → Neu*: Titel, Inhalt, Teilnehmende, „Wiederholung fällig
  am“. Teilnehmende bestätigen am Handy „verstanden“ oder stellen eine Rückfrage. Vor Ablauf erscheint die Einweisung
  unter „Wiederholung fällig“.
- **MPF:** `EIW_STAMM` mit Teilnehmenden und Rückmeldung (`EIW_PERS`) und behandelten Geräten (`EIW_MAT`).

## Einsatz

### S7 – Einsatz anlegen und Fahrzeugbericht schreiben
- **Wer:** Einsatzleitung oder Funkzentrale legt an, die Fahrzeugführung schreibt den Bericht.
- **Ablauf:** *Einsätze → Einsatz anlegen*: Stichwort, Straße, Ort; die Alarmzeit ist „jetzt“. Die Fahrzeugführung meldet
  sich persönlich am Tablet an, besetzt den Sitzplan, trägt Atemschutz, Zeiten, Kilometer und Geräte ein, beantwortet
  die Fragen zum Stichwort und sendet ab. Ohne Netz bleibt der Entwurf auf dem Gerät. Mitglieder buchen sich nicht selbst
  ein. Kräfte im Gerätehaus trägt die Einsatzleitung oder die Funkzentrale ein.

### S8 – Einsatz abschließen (Atemschutznachweis, Geräteprüfung)
- **Wer:** Einsatzleitung (Recht *Einsätze abschließen*).
- **Ablauf:** Fehlende Fahrzeugberichte anmahnen, Gesamtbericht mit Textbausteinen ergänzen, Atemschutz-Einträge
  bestätigen, *Einsatz abschließen*. Danach sind Änderungen nur mit Begründung möglich (Protokoll im Einsatz).
- **Ergebnis:** Bestätigte Atemschutzeinsätze zählen als Nachweis am Mitglied. Alle eingesetzten Geräte sowie die
  benutzten Pressluftatmer und Masken stehen als „Nach Einsatz prüfen“ in der Fälligkeitsliste des Gerätewarts (S10).
- **MPF:** noch nicht übertragen (Codes der Einsatzkategorien müssen am MPF-Client bestimmt werden).
- **Einsatzbestätigung:** Die Einsatzleitung öffnet im Einsatz „Einsatzbestätigung“, prüft Zeiten und Aufschlag und wählt die
  Teilnehmenden. Sie sendet das PDF per E-Mail oder lädt die Word-Datei zum Unterschreiben und Stempeln herunter.

### S22 – Reicht die Mannschaft?
- **Wer:** Einsatzleitung oder Zugführung. **Ablauf:** *Qualifikationen → Einsatzbereitschaft*: Bedarf je Funktion und
  nötige Nachweise festlegen. Die Seite zeigt, wie viele Personen einsetzbar sind, was in 90 Tagen abläuft und wem was
  fehlt. Mitglieder sehen unter *Meine Nachweise* ihren Stand und reichen ein Foto der Urkunde ein; es zählt nach Prüfung.

### S23 – Unfall melden
- **Wer:** wer im Einsatz führt. **Ablauf:** am Einsatz oder an der Übung *Unfall melden*. Lesen und abschließen darf nur
  die Rolle „Unfallmeldungen“; sie bekommt eine Aufgabe im Eingang ohne Namen.

## Geräte & PSA

### S9 – Einsatzjacke ausgeben und zurücknehmen
- **Wer:** Kleiderkammer. **Ablauf:** Stück scannen → *Ausgeben an* Mitglied; Rücknahme ebenso.
- **MPF:** Zuteilung am Stück, Zuteilungshistorie, Ausrüstungsliste der Person (`PER_AUSR`) und Zuteilungsprotokoll
  (`<G>_PROTO` Rückgabe/Zuteilung) – genau wie der MPF-Client es schreibt.

### S10 – Prüfung am Arbeitsplatz des Gerätewarts
- **Wer:** Gerätewart (Recht *prüfen* in der Gerätegruppe). **Ablauf:** *Prüffristen* zeigt Fälliges (inkl. „Nach
  Einsatz prüfen“); Stück scannen, Prüfvorlage mit Messwerten ausfüllen, Prüfstelle aus dem Adressbuch wählen,
  Prüfprotokoll anhängen. „Bestanden“ geht nur mit vollständigen Prüfpunkten im Soll. Mängel: Status „defekt“; wieder
  einsatzbereit ist das Stück erst nach einer Reparatur oder bestandenen Prüfung.
- **MPF:** `<G>_PRUEF` mit Messwerten (`_WERTE_L2`), Handzeichen der prüfenden Person, Prüfstelle als Verweis
  (`*_PRUEF_ORT_INDEX`), Dokument an der Prüfung; Reparatur in `<G>_REPA`.

### S11 – Prüfbericht einer Fremdfirma einlesen
- **Wer:** Gerätewart. **Ablauf:** PDF-Prüfbericht hochladen; der JF Manager erkennt Stücke und Ergebnisse, die
  Zuordnung wird bestätigt.
- **MPF:** je Stück ein Prüfeintrag mit dem Bericht als Dokument.

### S12 – Gerät auf ein Fahrzeug verladen
- **Wer:** Gerätewart. **Ablauf:** Stück bearbeiten → *Auf Fahrzeug* + Geräteraum (z. B. G3), oder Mehrfachaktion
  „Verladen“ im Bestand.
- **MPF:** Zuteilung an `FZG_STAMM` mit Laderaum und eine Zeile in der Beladeliste `FZG_AUSR` des Fahrzeugs.

### S24 – Werkstatt planen
- **Wer:** Gerätewart. **Ablauf:** *Werkstätten*: Aufträge stehen als Arbeitspakete zusammen und lassen sich gemeinsam
  einplanen. *Prüfkalender* zeigt alle Werkstätten, die man sehen darf. *Serienprüfung* erfasst Messwerte je Stück, am PC
  als Tabelle, am Smartphone nacheinander per Scan. Rückruf, Ersatz während der Reparatur, fehlende Beladung und
  Flaschenfüllungen laufen ebenfalls über die Werkstatt.
- **MPF:** nur Prüfergebnis, Messwerte und Frist; Pakete und Termine bleiben im JF Manager.

### S13 – Medizinprodukt erfassen (Rettungsbrett, Defibrillator)
- **Wer:** Gerätewart Medizinprodukte. **Ablauf:** Neues Stück in der Gruppe *Medizinprodukte*; unter
  „Medizinprodukt“ CE-Kennnummer, Risikoklasse, Norm, UMDNS, Firmware eintragen (Bestandsverzeichnis).
- **MPF:** `GMP_STAMM` mit denselben Feldern; Prüfungen in `GMP_PRUEF`.

### S14 – Fahrzeugakte, Fahrten und Tanken
- **Wer:** Maschinist. **Ablauf:** In der Fahrzeugakte Fahrt, Tankvorgang, Betriebsstunden oder Mangel erfassen; die
  Tank-PIN zeigt der JF Manager nur auf ausdrücklichen Abruf.
- **MPF:** `FZG_FAHRT`/`FZG_TANK`/`FZG_BETRIEB`/`FZG_MANGEL`; die Tank-PIN geht nie über den Ausgangsweg, sondern wird
  vom Connector gezielt abgefragt.

### S15 – Artikel mit Bild und Datenblatt
- **Wer:** Kleiderkammer/Gerätewart. **Ablauf:** *Stammdaten → Artikel*: Foto und Datenblatt hochladen, Prüfarten
  auf passende Artikel beschränken. Am Handy klappt der Bestandsbaum nach der Auswahl ein.
- **MPF:** keine Entsprechung (MPF kennt keine Artikel); die gemeinsamen Felder werden in jedes Stück geschrieben.

## Adressbuch

### S16 – Neuen Lieferanten anlegen und am Gerät hinterlegen
- **Wer:** Verwaltung/Gerätewart (Recht *Adressbuch pflegen*). **Ablauf:** *Adressbuch → Neue Adresse → Lieferant*,
  Kundennummer und Ansprechperson eintragen; PLZ schlägt den Ort vor. Danach im Stück *Lieferant* auswählen.
- **MPF:** `LIF_STAMM` mit nächster freier Nummer und Adressblock, Ansprechperson in `LIF_ANSPR`, am Stück
  `*_LIEFERANT_INDEX`.

### S17 – Wer prüft unsere Leitern?
- **Wer:** jede Person mit Leserecht Adressbuch. **Ablauf:** Adresse öffnen → „Verwendet bei“ zeigt die Stücke, für
  die die Firma Hersteller ist, und die Prüfarten, für die sie Prüfstelle ist; Anruf mit einem Tipp.

## Verwaltung und Ablösung

### S18 – MPF-Benutzer übernehmen
- **Wer:** Rollenverwaltung. **Ablauf:** *Benutzer aus MPF*: Vorschläge prüfen, Rechte anpassen, freigeben. Nichts wird
  automatisch wirksam, nie Superuser, keine Selbstfreigabe; Passwörter werden nie gelesen.

### S19 – Konflikt nach gleichzeitiger Änderung
- **Wer:** Verwaltung. **Ablauf:** Dieselbe Telefonnummer wurde in MPF und im JF Manager geändert → Konflikt erscheint
  unter *MPF-Anbindung*; „MPF“ oder „JF Manager“ wählen, der Connector schreibt den Wert auf die andere Seite.

### S20 – Verbindung weg (Internet am Gerätehaus gestört)
- **Ablauf:** Beide Seiten arbeiten weiter. Nach dem Wiederverbinden holt der Connector die Änderungen beider Seiten
  nach; im Admin-Bereich steht die Zeit ohne Verbindung.

### S21 – Ablösung von MPF (Phase J)
- **Wer:** Verwaltung (Recht MPF-Anbindung). **Ablauf:** *Verwaltung → MPF-Anbindung → Ablösung*: Bereiche anhaken, die
  nur noch im JF Manager gepflegt werden (z. B. Kleiderkammer). Beim nächsten Vollabgleich stehen sie in MPF für alle
  Benutzer außer MPF-Administratoren auf „nur lesen“ (`BEN_RECHT = 1`, `BEN_RIGHTS_IS_DIRTY = 1`); die Seite zeigt, wie
  viele Rechte bei wie vielen Benutzern umgestellt sind. Haken entfernen stellt die gemerkten Rechte wieder her
  (gegen die Kopie getestet: 40 Rechte eines Benutzers gesenkt und wieder hergestellt).
- **Später:** Bereich für Bereich wird der JF Manager führend; Rechte werden aus dem JF Manager nach MPF
  zurückgeschrieben, dort führende Module auf „nur lesen“ gesetzt. Zum Schluss Abschalten des Connectors und
  Archivierung der MPF-Datenbank.

## Offene Punkte (Stand 2026-12-13)

- Einsätze nach MPF schreiben (S8) – Codes der Einsatzkategorien am MPF-Client bestimmen.
- Fristen-Vorwarnzeiten je Benutzer (`BEN_TERMIN`) – im JF Manager gibt es feste Fälligkeitsstufen (7/30/90 Tage).
- Im JF Manager angelegte Benutzer und Rollen nach MPF schreiben (`BEN_STAMM`/`BEN_RECHT`/`BEN_ABT`), Abschalten des
  Connectors (S21).
