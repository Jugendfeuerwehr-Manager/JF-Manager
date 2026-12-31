# Änderungsprotokoll

Alle nennenswerten Änderungen je Version. Der Abschnitt einer Version wird beim Release automatisch in die GitHub-Releasebeschreibung übernommen.

## [Unreleased]

Die Jahresmeldung fragt jetzt dasselbe ab wie das Statistikportal der Deutschen Jugendfeuerwehr und rechnet die Aktivitäten aus dem Dienstbuch aus.

### Hinweise zum Update

Eine Datenbankmigration, keine Änderung an Rollenvorlagen oder vergebenen Rechten. Vorhandene Dienste haben noch keine Zuordnung; das geht gesammelt unter **Mitglieder › Jahresmeldung › Dienste zuordnen**. Festgeschriebene Meldungen bleiben unverändert.

### Neu

- **Jahresmeldung wie im Portal:** Die Reiter Mitglieder, Altersstruktur, Aktivitäten und Aktivitäten Anzahl folgen dem Statistikportal. Neu sind die Unter-27-Jährigen in der Einsatzabteilung, die 16 Ja/Nein-Fragen und die Gruppenabende nach Art, mit Dauer, Betreuenden und Tagesveranstaltungen. Eine Liste zeigt, was für das Portal noch fehlt.
- **Dienste zählen für die Statistik:** Bei jedem Dienst wählst du, als was er zählt oder dass er nicht zählt. Daraus entstehen Anzahl, Dauer und Ja-Antworten. Austritt und Abteilungswechsel zeigen weiterhin vorab, wo sie in der Jahresmeldung landen.
- **Jahresmeldung abschaltbar:** Unter **Einstellungen › Module** lässt sie sich für die ganze Organisation ausschalten, zum Beispiel für Sportvereine. Folien für den Jahresbericht und Fragen zur Statistik verschwinden mit, Daten bleiben erhalten.

## [3.21.1] – 2026-12-31

Im Ablaufplan einer Übung nutzt die Bibliothek jetzt die volle Höhe.

### Hinweise zum Update

Gegenüber 3.21.0 keine Datenbankmigration, keine Änderung an Rollenvorlagen oder vergebenen Rechten. Als root:

```bash
jfctl backup create
jfctl update --version 3.21.1
jfctl doctor
```

- Bereits geöffnete Browserfenster und die installierte App nach dem Update einmal neu laden.
- Wer 3.21.0 überspringt, beachtet zusätzlich die Hinweise zu 3.21.0 mit drei Datenbankmigrationen und einem neuen Recht.
- Wer von einer Version vor 3.12.0 aktualisiert, beachtet zusätzlich die Hinweise zu 3.12.0.

### Geändert

- **Bibliothek im Ablaufplan über die volle Höhe:** Die Bausteine stehen jetzt neben Kopfzeile und Plan statt nur neben dem Plan. So sind mehr Bausteine auf einen Blick zu sehen.

## [3.21.0] – 2026-12-31

Abteilungen können ihren Übungskalender über einen geheimen Link mit Monitoren und Alarmierungssoftware wie Alamos FE2 teilen.

### Hinweise zum Update

Drei Datenbankmigrationen (Kalender-Links, Übungen, neues Recht). Das neue Recht **Kalender-Links verwalten** erhalten nur die Standardrollen Jugendwart und Abteilungsjugendwart. Als root:

```bash
jfctl backup create
jfctl update --version 3.21.0
jfctl doctor
```

- Bereits geöffnete Browserfenster und die installierte App nach dem Update einmal neu laden.
- Wer den Kalender-Link nutzen möchte, schaltet **Kalender-Abo erlauben** unter **Einstellungen → Dienste** ein, falls es noch aus ist.
- Wer den Link kennt, sieht die veröffentlichten Übungen der Abteilung. Gebt ihn nur an Systeme weiter, die ihn brauchen.
- Wer von einer Version vor 3.12.0 aktualisiert, beachtet zusätzlich die Hinweise zu 3.12.0.

### Neu

- **Kalender-Link für Monitor und Alarmierungssoftware:** Abteilungsjugendwarte und Jugendwarte legen in der **Ausbildung** über **Kalender-Link** eine geheime ICS-Adresse für ihre Abteilung an, die zum Beispiel Alamos FE2 abonnieren kann. Sie liefert die veröffentlichten Übungen mit Titel, Zeit, Ort und Beschreibung, aber ohne Zu- und Absagen und ohne Namen. In den Einstellungen einer Übung lässt sich der Haken **Im Kalender-Link der Abteilung zeigen** herausnehmen. Voraussetzung ist **Kalender-Abo erlauben** unter **Einstellungen → Dienste**. Mit FE2 selbst ist der Link noch nicht erprobt. [Anleitung](https://github.com/Jugendfeuerwehr-Manager/JF-Manager/blob/main/docs/handbook/operators/training.md)
- Die Standardrollen Jugendwart und Abteilungsjugendwart erhalten beim Update das neue Recht **Kalender-Links verwalten**. Eigene Rollen bekommen es nicht automatisch.

## [3.20.0] – 2026-12-31

Sicherungen laufen im Betrieb, ohne die Anwendung anzuhalten. Push-Mitteilungen schalten sich nach einem abgelaufenen Login beim Anmelden von selbst wieder ein.

### Hinweise zum Update

Keine Datenbankmigration, keine Änderung an Rollenvorlagen oder vergebenen Rechten. Als root:

```bash
jfctl backup create
jfctl update --version 3.20.0
jfctl doctor
```

- Bereits geöffnete Browserfenster und die installierte App nach dem Update einmal neu laden.
- Wer beim Update gerade abgemeldet ist, schaltet Push auf dem Gerät einmal neu ein.
- Die Sicherung im Betrieb ist noch nicht auf einem produktiven Server oder einer echten Synology erprobt, das erneute Einschalten von Push noch nicht auf einem echten iPhone. Probleme bitte als [Issue](https://github.com/Jugendfeuerwehr-Manager/JF-Manager/issues) melden.
- Wer von einer Version vor 3.12.0 aktualisiert, beachtet zusätzlich die Hinweise zu 3.12.0.

### Geändert

- **Sicherung ohne Unterbrechung:** `jfctl backup create` und die nächtliche Sicherung halten die Anwendung nicht mehr an. Datenbank und Uploads passen trotzdem zusammen, und bestehende Sicherungen bleiben wiederherstellbar. Nur wenn die Uploads auf einem eigenen Laufwerk liegen, hält `jfctl` die Anwendung weiterhin kurz an und meldet das. Update und Wiederherstellung brauchen unverändert ein Wartungsfenster. Die erste Sicherung nach dem Update liest alle Uploads einmal neu ein und kann deshalb länger dauern, belegt aber kaum zusätzlichen Platz. [Beschreibung](https://github.com/Jugendfeuerwehr-Manager/JF-Manager/blob/main/docs/operations/ops-backup-restore-update.md)

### Behoben

- **Push bleibt nach dem Anmelden aktiv:** Nach dem Abmelden oder einer abgelaufenen Sitzung schaltet die App Push-Mitteilungen für dasselbe Konto von selbst wieder ein, mit der bisherigen Auswahl. Bisher musste man sie im Profil jedes Mal neu aktivieren. Verlangt das Gerät ein Antippen, erscheint oben ein Hinweis mit Knopf. Wer Push ausgeschaltet hat, bekommt es nicht ungefragt zurück. ([#132](https://github.com/Jugendfeuerwehr-Manager/JF-Manager/issues/132))
- **Push bei abgelaufener Sitzung:** Wer beim erneuten Anmelden den Schritt mit dem zweiten Faktor abbrach, verlor dabei die Push-Mitteilungen auf dem Gerät. Sie laufen jetzt weiter.

## [3.19.0] – 2026-12-30

Der JF-Manager lässt sich mit einem Befehl installieren, und `jfctl` hat ein Menü mit Pfeiltasten. Auf einer Synology richtet es auch Reverse Proxy und Zertifikat ein.

### Hinweise zum Update

Keine Datenbankmigration, keine Änderung an Rollenvorlagen oder vergebenen Rechten. Als root:

```bash
jfctl backup create
jfctl update --version 3.19.0
jfctl doctor
```

- Ist das bisherige Menü von `jfctl` noch geöffnet, nach dem Update beenden und neu starten.
- Das neue Menü und die Installation mit einem Befehl sind noch nicht auf einem echten Proxmox-Host, einer echten Synology oder einem frischen Server erprobt. Die Einzelbefehle von `jfctl` bleiben. Probleme bitte als [Issue](https://github.com/Jugendfeuerwehr-Manager/JF-Manager/issues) melden.
- Wer von einer Version vor 3.12.0 aktualisiert, beachtet zusätzlich die Hinweise zu 3.12.0.

### Neu

- **Installation mit einem Befehl:** Ein einziger Befehl lädt das neueste Release, prüft es und startet den Assistenten, auf einem Proxmox-Host samt eigenem Container. Der Assistent stellt weniger Fragen und zeigt Auswahllisten. [Anleitung](https://github.com/Jugendfeuerwehr-Manager/JF-Manager/blob/main/docs/operations/ops-install.md)
- **Menü für den Server:** `sudo jfctl` öffnet ein farbiges Menü mit Pfeiltasten. Status und Prüfung erscheinen als Liste, bei Problemen schlägt sie den passenden Befehl vor. Sicherungen lassen sich durchblättern, prüfen und wiederherstellen. Beim Update wählst du aus den Releases auf GitHub und kannst vorher die Neuerungen lesen. Zusätzliche Pakete sind nicht nötig.
- **Einstellungen mit Erklärung:** Unter **Konfiguration** steht zu jedem aufgeführten Parameter eine Erklärung mit Beispielen, und du kannst den Wert gleich ändern. Ohne Menü helfen `jfctl config list` und `jfctl config explain`.
- **Nichts mehr vergessen nach Änderungen:** `jfctl` erkennt, wenn eine geänderte Einstellung noch einen Neustart oder einen anderen Befehl braucht, und erledigt das mit `jfctl apply`.
- **Proxmox und Synology im Menü:** Auf einem Proxmox-Host öffnet der Installationsbefehl ein Menü für vorhandene JF-Manager-Container: verwalten, starten, Snapshot, zurücksetzen, sichern. Beim Anlegen wählst du Storage und Netzwerkbrücke aus Listen. Auf einer Synology führt das Menü von `jfctl` zu Reverse Proxy und Zertifikat.
- **Reverse Proxy und Zertifikat auf der Synology:** `jfctl synology setup` legt beides nach einer Vorschau und Rückfrage in DSM an, `jfctl doctor` behält Ziel und Ablaufdatum im Blick. Vorhandene Einträge bleiben unverändert. Das Anlegen ist noch nicht auf einem echten Gerät erprobt, siehe [Anleitung](https://github.com/Jugendfeuerwehr-Manager/JF-Manager/blob/main/docs/operations/ops-synology.md).

## [3.18.0] – 2026-12-30

Vorlagen für Urkunden und Serienbriefe können eigene Felder haben. In der Jahresmeldung zählt der Übertritt in den Einsatz jetzt auch dann richtig, wenn jemand im Spielmannszug bleibt.

### Hinweise zum Update

Zwei kleine Datenbankmigrationen (Dokumentvorlagen, Art der Abteilung), keine Änderung an Rollenvorlagen oder vergebenen Rechten. Als root:

```bash
jfctl backup create
jfctl update --version 3.18.0
jfctl doctor
```

- Bereits geöffnete Browserfenster und die installierte App nach dem Update einmal neu laden.
- Habt ihr einen Spielmannszug, eine Altersabteilung oder Ähnliches als eigene Abteilung? Dann dort unter **Mitglieder › Jahresmeldung › Organisation** die Art **Sonstige Abteilung** wählen. Frühere Wechsel zeigt danach `jfctl admin check-memberships`, mit `--fix` werden sie korrigiert.
- Wer von einer Version vor 3.12.0 aktualisiert, beachtet zusätzlich die Hinweise zu 3.12.0.

### Neu

- **Eigene Felder in Urkunden und Serienbriefen:** Schreibst du in eine Word- oder PowerPoint-Vorlage ein Feld, das der JF-Manager nicht kennt, etwa `{{ jahr }}`, fragt er beim Erstellen nach dem Inhalt. Der gilt für alle oder steht in einer Tabelle je Mitglied, in die sich auch Zellen aus Excel einfügen lassen. So passt dieselbe Vorlage jedes Jahr. Nach dem Hochladen zeigt der JF-Manager die gefundenen Felder und weist auf mögliche Tippfehler hin.

### Geändert

- **Folien auch im Dienstbuch:** Die Präsentation für den Jahresbericht gibt es jetzt auch in der Anwesenheitsauswertung, direkt neben dem PDF. Voraussetzung ist wie bisher das Recht, die Jahresmeldung zu sehen.

### Behoben

- **Übertritt in den Einsatz mit Spielmannszug:** Wechselte jemand von der Jugend in den Einsatz und blieb im Spielmannszug, zählte das in der Jahresmeldung als sonstiger Abgang ohne Grund. Mit der neuen Art **Sonstige Abteilung** für den Spielmannszug zählt es als Abgang in die Einsatzabteilung.

### Dokumentation

- **Beispiele für die Ersteinrichtung:** Das Handbuch zeigt für fünf Organisationen, von der einzelnen Jugendfeuerwehr bis zum Sportverein, welche Abteilungen, Gruppen und Rollen passen.

## [3.17.0] – 2026-12-28

Aus der Jahresmeldung entsteht auf Knopfdruck eine fertige PowerPoint-Präsentation. Am Handy bleiben Eingabefelder über der Tastatur sichtbar.

### Hinweise zum Update

Keine Datenbankmigration, keine Änderung an Rollenvorlagen oder vergebenen Rechten. Als root:

```bash
jfctl backup create
jfctl update --version 3.17.0
jfctl doctor
```

- Bereits geöffnete Browserfenster und die installierte App nach dem Update einmal neu laden.
- Wer von einer Version vor 3.12.0 aktualisiert, beachtet zusätzlich die Hinweise zu 3.12.0.

### Neu

- **Folien für den Jahresbericht:** Unter **Mitglieder › Jahresmeldung** erstellt „Folien (PowerPoint)“ eine fertige Präsentation mit Logo und Farbe der Organisation: das Jahr in Zahlen, Zu- und Abgänge, Alter, Teilnahme, Abzeichen und Aktivitäten, dazu Platz für Fotos und den Ausblick. Diagramme und Texte sind änderbar, in den Notizen stehen Hinweise zum Vortragen. Die Folien enthalten keine Namen.

### Behoben

- **Tastatur verdeckte Eingaben am Handy:** Fenster, die von unten kommen, lagen beim Tippen hinter der Tastatur. Feld und Tasten bleiben jetzt darüber sichtbar, in kurzen Eingaben, langen Formularen, Filtern und im Elternportal.

## [3.16.0] – 2026-12-28

Die Teilnahme an Übungen hat eine eigene Seite, die Anwesenheit lässt sich ohne Excel auswerten und als PDF ablegen. Fenster und Rückfragen sind am Handy einheitlich bedienbar. Außerdem laufen die nächtlichen Sicherungen wieder zuverlässig.

### Hinweise zum Update

Keine Datenbankmigration, keine Änderung an Rollenvorlagen oder vergebenen Rechten. Als root:

```bash
jfctl backup create
jfctl update --version 3.16.0
jfctl doctor
```

- **Nächtliche Sicherung prüfen:** Auf Systemen mit älterem systemd, etwa Synology-NAS, kann sie bisher unbemerkt ausgefallen sein. `jfctl backup list` zeigt, wann zuletzt eine Sicherung der Art `scheduled` entstand. `jfctl doctor` meldet jetzt, wenn sie älter als 26 Stunden ist, und kann deshalb bis zur ersten Nacht nach dem Update eine Warnung zeigen.
- Bereits geöffnete Browserfenster und die installierte App nach dem Update einmal neu laden.
- Wer von einer Version vor 3.12.0 aktualisiert, beachtet zusätzlich die Hinweise zu 3.12.0.

### Neu

- **Teilnahme als eigene Seite:** Jede Übung hat oben einen festen Umschalter „Ablauf | Teilnahme“, am Handy und am Computer. Die Seite zeigt Teilnehmende und Betreuende mit Zusagen, offenen Antworten und Gründen. Offene Antworten werden mit einem Tipp erfasst, der Grund lässt sich danach ergänzen, und ein Versehen ist direkt korrigierbar.
- **Teilnahme schon in der Übersicht:** Die Liste der Übungen und die Tagesansicht im Kalender zeigen, wie viele dabei sind und wie viele Antworten fehlen. Ein Tipp darauf öffnet die Teilnahme.
- **Anwesenheit auswerten ohne Excel:** Die Anwesenheitsauswertung zeigt jetzt auch, wer wann bei welchem Dienst war, wo die Dienste stattfanden und wie sich Gruppen und Abteilungen unterscheiden. Zeitraum und Gruppe lassen sich frei wählen, das Vorjahr steht zum Vergleich daneben. Ein Tipp auf einen Namen zeigt alle Dienste dieser Person (#111).
- **PDF für die Jahresdokumentation:** Mit Logo und Farbe der Organisation, Vorschau und wählbaren Inhalten: Übersicht, Personen, Raster im Querformat, Dienste und Einzelnachweise mit Unterschriftenzeile.
- **Auswertung als Excel-Datei:** Dieselbe Auswahl als Datei, für Konten mit dem Recht, Mitglieder zu exportieren.
- **Eigener Begriff für Betreuende:** Unter **Einstellungen → Auftritt → Bezeichnungen** lässt sich festlegen, ob sie Betreuende, Trainer oder Ausbilder heißen. Der Begriff steht in der Auswertung, im PDF, in der Excel-Datei und als Überschrift im Dienst.

### Geändert

- **Zuteilung:** Am Handy stehen Positionen und Bewerbungen nacheinander, „Platz besetzen“ zeigt passende Personen zuerst. Am Computer geht es weiter mit der Maus oder per Klick. Der Entwurf speichert sich selbst, sichtbar wird er wie bisher erst mit „Veröffentlichen“.
- **„Um Rückmeldung bitten“ fragt vorher nach**, weil sofort Nachrichten verschickt werden.
- **Einstellungen der Teilnahme** haben eine eigene Seite. Am Handy ist jedes Thema eine Zeile mit dem aktuellen Wert und klappt beim Antippen auf.
- **Ablauf am Handy:** Die Seite behält die Navigation der App, weitere Aktionen liegen hinter den drei Punkten.
- **Mitglieder öffnen sofort:** Die App holt nach dem Start im Hintergrund die Mitglieder der Abteilung. Name, Status, Gruppen, Notfallkontakte und Anschrift stehen damit beim Öffnen gleich da. Bemerkungen, Gesundheitsangaben und Ausweisnummern werden weiterhin erst mit dem einzelnen Mitglied geladen.
- **Laden, was man sieht:** Am Handy fragt die Mitgliedsseite Teilnahme, Qualifikationen und Einträge erst ab, wenn der Abschnitt ins Bild kommt. Für Änderungsverlauf, Einwilligungen und Kontoverknüpfung gilt das auf allen Geräten.
- **Mehr im Voraus geladen:** Übungen des Monats, Listen und Bestellungen stehen beim ersten Öffnen meist schon bereit, ebenso die nächste Seite bei Mitgliedern, Eltern und Diensten und die Nachbarmonate im Übungskalender. Ein Dienst zeigt Thema und Zeit sofort. Bei eingeschaltetem Datensparmodus unterbleibt das Vorausladen.
- **Rückfragen einheitlich:** Rückfragen wie „Löschen?“ oder „Seite verlassen?“ sehen überall gleich aus. Am Handy kommen sie von unten mit großen Tasten. Die Abfragen des Browsers, die manche Handys unterdrücken, gibt es nicht mehr.
- **Fenster am Handy:** In der ganzen App füllen Formulare den Bildschirm und haben oben einen Zurück-Pfeil, die Tasten bleiben unten in Reichweite. Kurze Eingaben kommen von unten. Die Zurück-Taste schließt zuerst das offene Fenster, statt die Seite zu verlassen.
- **Aufnahme:** Der einmalige Code eines neuen Vouchers bleibt sichtbar, bis „Fertig“ angetippt wird. Fehler beim Speichern stehen direkt im Formular.

### Behoben

- Die Liste der Bestellungen zeigt die Status der Artikel wieder an.
- Die Tabellen der Aufnahme (Voucher, Sitzungen, Textbausteine) machen die Seite am Handy nicht mehr breiter als den Bildschirm.
- **Zurück zur selben Stelle, auch über die Links der App:** „Mitglieder“, „Dienstbuch“ und die anderen Zurück-Links führten immer an den Anfang der Liste und auf Seite 1. Sie führen jetzt zur selben Stelle, Seite und Filterung zurück, auch nach dem Bearbeiten.
- **Schwimmen ohne Leserecht:** Wer die Angabe nicht sehen darf, las auf der Mitgliedsseite „Kann nicht schwimmen“. Die Zeile fehlt jetzt.
- **Nächtliche Sicherung und Wartung fielen aus:** Startete eine Aufgabe gleichzeitig mit der Synchronisation, die alle fünf Minuten läuft, brach sie ohne Fehlermeldung ab. Betroffen waren neben der Sicherung auch das Löschen nach Aufbewahrungsfristen, das Beenden von Elternzugängen und die Tageszusammenfassung. Die Aufgaben warten jetzt bis zu 30 Minuten und melden einen Fehlschlag, wenn es dann immer noch nicht geht.
- **`jfctl doctor` prüft die geplante Sicherung:** Eine frische Sicherung von einem Update verdeckt nicht mehr, dass der Zeitplan nicht läuft.
- **Restic auf NAS-Systemen:** Die mitgelieferte Aktualisierung von Restic scheiterte mit „startet nicht auf diesem System“, wenn `/tmp` keine Programme ausführen darf, zum Beispiel auf Synology.

## [3.15.0] – 2026-12-27

Die Navigation ist nach Bereichen geordnet, am Computer und am Handy gleich. Am Handy gibt es ein neues Menü und eine frei wählbare mittlere Taste.

### Hinweise zum Update

Eine Datenbankmigration in `users` für die gewählte mittlere Taste am Handy, keine Änderung an Rollenvorlagen oder vergebenen Rechten. Als root:

```bash
jfctl backup create
jfctl update --version 3.15.0
jfctl doctor
```

- Bereits geöffnete Browserfenster und die installierte App nach dem Update einmal neu laden.
- **Protokoll** steht jetzt unter **Einstellungen → System**. Gespeicherte Adressen leiten weiter.
- Wer von einer Version vor 3.12.0 aktualisiert, beachtet zusätzlich die Hinweise zu 3.12.0.

### Neu

- **Übersichtliche Seitenleiste:** Statt einer langen Liste zeigt die Leiste einen Eintrag je Bereich. Ein Klick öffnet die erste Seite des Bereichs, die übrigen Seiten stehen darunter. Bleibt die Maus auf einem anderen Bereich stehen, erscheinen dessen Seiten daneben. Die Leiste lässt sich schmal stellen und zeigt dann nur Symbole.
- **Menü am Handy:** Das Menü füllt den Bildschirm und zeigt alle Module nach Bereichen geordnet auf einer Ebene. Es öffnet sich beim aktuellen Bereich, und über jeder Seite steht, wozu sie gehört. Start, Eingang, Suche und Menü bleiben unten immer erreichbar.
- **Mittlere Taste am Handy wählen:** Im Menü unter „Mittlere Taste wählen“ legst du dein wichtigstes Modul in die Mitte der unteren Leiste. Ohne eigene Wahl stehen dort die Mitglieder, bei Konten für die Materialverwaltung das Inventar.

### Geändert

- **Inventar ohne Reiter:** Ausgabe, Ausgegeben, Bestand und Bestellungen sind eigene Seiten im Bereich Material. Artikel, Lagerorte, Kategorien und Buchungsverlauf liegen gemeinsam unter „Stammdaten“, Formulare und Textbausteine der Aufnahme unter „Vorlagen“. Alte Adressen führen weiter zur richtigen Seite.

## [3.14.1] – 2026-12-27

Fehlermeldungen nennen jetzt den Grund und bleiben lesbar, E-Mail-Vorlagen lassen sich wieder zuverlässig speichern. Außerdem öffnen sich Seiten schneller.

### Hinweise zum Update

Keine Datenbankmigration, keine Änderung an Rollenvorlagen oder vergebenen Rechten. Als root:

```bash
jfctl backup create
jfctl update --version 3.14.1
jfctl doctor
```

- Bereits geöffnete Browserfenster und die installierte App nach dem Update einmal neu laden.
- Ließ sich eine E-Mail-Vorlage bisher wegen fehlender Pflichtlinks nicht speichern, ergänzt **Fußzeile einfügen** sie.
- Wer von einer Version vor 3.12.0 aktualisiert, beachtet zusätzlich die Hinweise zu 3.12.0.

### Geändert

- **Schnellere Seitenwechsel:** Listen und Übersichten, die du schon geöffnet hattest, stehen beim nächsten Mal sofort da. Der JF-Manager fragt im Hintergrund nach und übernimmt, was sich inzwischen geändert hat. Das gilt auch für die Mitgliedsseite.
- **Kein Warten bei jedem Klick:** Konten ohne Recht auf die allgemeinen Einstellungen, also die meisten Betreuenden, warteten bisher bei jedem Seitenwechsel auf eine zusätzliche Serverantwort. Das entfällt.
- **Schnellerer Start:** Die App lädt beim Öffnen mehrere Dinge gleichzeitig statt nacheinander und holt die übrigen Seiten danach im Hintergrund. Bei eingeschaltetem Datensparmodus unterbleibt das.
- **Übergänge zwischen Seiten:** Seiten blenden kurz über, beim Öffnen eines Eintrags nach vorn, beim Zurückgehen nach hinten. Kopfzeile und Navigation bleiben stehen. Wer im Gerät weniger Bewegung eingestellt hat, sieht keine Animation. Ältere Browser wechseln ohne Übergang.
- **Zurück zur selben Stelle:** Wer aus einem Eintrag zurückgeht, landet in der Liste wieder dort, wo er war. Neue Seiten beginnen oben.
- **Weniger Datenbankabfragen:** Mitgliederliste, Dienstbuch und Übungskalender fragen die Datenbank nicht mehr für jede Zeile einzeln ab.

### Behoben

- **E-Mail-Vorlagen speichern:** Lehnt der JF-Manager eine Vorlage ab, bleibt der Grund jetzt über dem Editor stehen. Bisher verschwand er nach etwa einer Sekunde und lag über den letzten Zeilen. Fehlen Pflichtlinks, fügt „Fußzeile einfügen“ sie mit einem Klick ein. Nach erfolgreichem Speichern erscheint außerdem keine falsche Fehlermeldung mehr (#110).
- Nach einem Update konnten Klicks in einem noch geöffneten Fenster ohne Wirkung bleiben. Die gewünschte Seite wird jetzt neu geladen.
- **Fehlermeldungen nennen den Grund:** Beim Speichern, Laden und Löschen zeigt der JF-Manager jetzt, was der Server beanstandet, statt nur „Fehler beim Speichern“. Das gilt unter anderem für Einstellungen, Inventar, Qualifikationen, Anhänge und Listen. Eine fehlende Verbindung wird als solche benannt.
- **Löschen noch verwendeter Einträge:** Kategorien, Artikel und Lagerorte, die noch verwendet werden, führten zu einem Serverfehler. Jetzt steht dort, wodurch sie noch verwendet werden.
- **Bilder in Übungsbausteinen:** Ein fehlgeschlagener Upload blieb unbemerkt und wird jetzt gemeldet.
- Fehlermeldungen bleiben mindestens acht Sekunden stehen. Bisher englische Meldungen sind übersetzt.

## [3.14.0] – 2026-12-27

Einstellungen, Personen und Rollen sind neu gestaltet. Dazu kommen ein Zähler am App-Symbol, eine Anleitung zum Installieren der App und das Kalender-Abo direkt unter „Meine Dienste“.

### Hinweise zum Update

Eine Datenbankmigration in `users`, keine Änderung an Rollenvorlagen oder vergebenen Rechten. Als root:

```bash
jfctl backup create
jfctl update --version 3.14.0
jfctl doctor
```

- Bereits geöffnete Browserfenster und die installierte App nach dem Update einmal neu laden.
- **Personen, Rollen und Abteilungen** findet ihr jetzt unter **Einstellungen → Zugang**. Gespeicherte Adressen leiten weiter.
- Wer die App schon installiert hat, sieht die neue Installationsanleitung im Browser möglicherweise noch einmal. Sie lässt sich schließen und bleibt dann weg.
- Wer von einer Version vor 3.12.0 aktualisiert, beachtet zusätzlich die Hinweise zu 3.12.0.

### Neu

- **Zähler am App-Symbol:** Die installierte App zeigt an ihrem Symbol dieselbe Zahl wie die Glocke, also offene Aufgaben und ungelesene Hinweise, im Portal ungelesene Hinweise. Das klappt auf iPhone und iPad, wenn Mitteilungen erlaubt sind, und am PC oder Mac mit Chrome oder Edge. Android zeigt stattdessen einen Punkt.
- **Anleitung zum Installieren:** Wer den JF-Manager im Browser öffnet, sieht auf der Übersicht einmal je Geräteart eine passende Anleitung für iPhone und iPad, Android oder den Computer. Im Profil lässt sie sich jederzeit nachlesen, jetzt auch im Portal.
- **Kalender-Abo unter „Meine Dienste“:** Ist das Kalender-Abo freigeschaltet, lässt es sich jetzt direkt dort anlegen und verwalten. Im Profil bleibt es ebenfalls erreichbar.

### Geändert

- **Einstellungen neu geordnet:** 13 Themen in fünf Gruppen, mit Suche nach einzelnen Feldern. Am Computer ersetzt die Themenliste die Modulnavigation, am Handy beginnst du auf der Übersicht. Änderungen speicherst oder verwirfst du in einer Leiste am unteren Rand; wer die Seite vorher verlässt, wird gefragt.
- **Personen, Rollen und Abteilungen** stehen jetzt in den Einstellungen unter **Zugang** statt unter „Benutzer & Rechte“. Je Person siehst du ihre Rollen Ort für Ort und was sie damit darf. Vor dem Übernehmen einer Rolle steht, welche Rechte dazukommen oder wegfallen.
- **Rechte als Stufen:** Nichts, Ansehen, Bearbeiten, Alles, mit Auge, Stift und Papierkorb. Sonderrechte wie Exportieren oder Gesundheit schaltest du einzeln dazu. „Einzelrechte“ heißen jetzt **Ausnahmen**, „Rollenvorlagen“ einfach **Rollen**. Vergebene Rollen und Rechte bleiben unverändert.
- **Portalzugänge** von Eltern und Mitgliedern sind in der Personenliste gekennzeichnet und stehen bei der Rollenvergabe nicht mehr zur Auswahl. Leitungen, die Rollen vergeben dürfen, sehen dort damit auch keine Namen von Eltern mehr.
- **Offene Rückmeldungen auf der Übersicht:** Der Hinweis steht jetzt ganz oben. Er zählt auch Dienste mit, bei denen du dich als verknüpftes Mitglied noch an- oder abmelden musst, ebenso die Zahl neben **Meine Dienste** in der Navigation.

## [3.13.1] – 2026-12-26

Behebt unlesbare E-Mails und zwei Fehler beim Aktivieren von Push-Mitteilungen.

### Hinweise zum Update

Keine Datenbankmigration, keine Änderung an Rollenvorlagen. Als root:

```bash
jfctl backup create
jfctl update --version 3.13.1
jfctl doctor
```

- Bereits geöffnete Browserfenster nach dem Update einmal neu laden. Wer Push bisher nicht aktivieren konnte, versucht es danach im Profil oder im Portal erneut.
- Unter **Einstellungen → E-Mail-Vorlagen** selbst angepasste Vorlagen und Layouts bleiben unverändert. Wer das neue Aussehen möchte, setzt ein angepasstes Layout auf den Standard zurück und löscht die angepasste Vorlage.
- Wer von einer Version vor 3.12.0 aktualisiert, beachtet zusätzlich die Hinweise zu 3.12.0.

### Geändert

- **Einheitliche E-Mails:** Benachrichtigungen, Bestellungen und Passwort-Mails haben jetzt denselben Aufbau mit dem Namen und der Farbe eurer Organisation, gut lesbaren Schaltflächen und durchgehender Du-Anrede. Lange Linkadressen stehen nur noch dort, wo man sie kopieren können muss.
- **Absagegrund in der E-Mail:** Sagt jemand aus dem Betreuungsteam ab, steht der ausgewählte Grund in der E-Mail an die Planenden. Der frei eingegebene Text bleibt in der Anwendung. Abmeldungen von Mitgliedern nennen weiterhin keinen Grund.

### Behoben

- **Unlesbare E-Mails:** Kopfzeile und Schaltflächen erschienen weiß auf hellem Grund, weil der Schutzfilter für HTML die Hintergrundfarbe entfernte. Der Filter verwirft jetzt nur noch die unzulässige Angabe und nicht mehr alle Farben daneben.
- **Push nach mehrfachem Anmelden aktivieren:** Abgemeldete oder neu installierte Apps blieben als Geräte gespeichert. Ab zehn Einträgen endete jede weitere Aktivierung mit „Request failed with status code 400“, zum Beispiel auf iPhones. Jetzt ersetzt ein neues Gerät das am längsten angemeldete, und beim Abmelden wird der Eintrag gleich gelöscht (#101).
- **Push auf Android aktivieren:** Chrome verwendet auf manchen Geräten eine weitere Push-Adresse von Google (`jmt17.google.com`). Der Server lehnte sie mit „Request failed with status code 400“ ab; jetzt wird sie akzeptiert.
- **Fehlermeldungen bei Push:** Schlägt das Aktivieren im Profil oder im Portal fehl, steht dort jetzt der Grund statt eines Statuscodes.

## [3.13.0] – 2026-12-25

Die Suche findet jetzt Einträge aus allen Bereichen und auch Namen, die nur ähnlich klingen.

### Hinweise zum Update

Keine Datenbankmigration, keine Änderung an Rollenvorlagen. Das Update legt weitere Suchindizes an; das dauert in der Regel wenige Sekunden. Als root:

```bash
jfctl backup create
jfctl update --version 3.13.0
jfctl doctor
```

- Bereits geöffnete Browserfenster nach dem Update einmal neu laden.
- Wer von einer Version vor 3.12.0 aktualisiert, beachtet zusätzlich die Hinweise zu 3.12.0.

### Neu

- **Suche über alle Bereiche:** Zusätzlich zu Mitgliedern, Eltern und Inventar findet die Suche jetzt Dienste, Ausbildungen, Bibliotheksblöcke, Bestellungen, Gruppen, Listen, Qualifikationen, Sonderaufgaben, Aufnahmeanträge, Dokumentvorlagen und Anhänge, jeweils mit Vorschau und passenden Aktionen. Es gelten die Rechte der einzelnen Bereiche; versteckte Dienste und Entwürfe bleiben verborgen.
- **Suche nach ähnlich klingenden Namen:** „Meier“ findet auch Maier, Mayer und Mayr, „Stefan“ auch Stephan. Die eingegebene Schreibweise steht oben.
- **Suche bei Tippfehlern:** Auch vertauschte Buchstaben wie in „Fishcer“ werden erkannt.
- **Demodaten:** Die Vorführdaten enthalten jetzt auch Inventarnummern, Barcodes, Aufnahmeanträge und Anhänge.

## [3.12.2] – 2026-12-25

Behebt zwei Fehler der globalen Suche. Das Update wird allen empfohlen, die 3.12.0 oder 3.12.1 einsetzen.

### Hinweise zum Update

Keine Datenbankmigration, keine Änderung an Rollenvorlagen. Als root:

```bash
jfctl backup create
jfctl update --version 3.12.2
jfctl doctor
```

- Bereits geöffnete Browserfenster nach dem Update einmal neu laden.
- Wer von einer Version vor 3.12.0 aktualisiert, beachtet zusätzlich die Hinweise zu 3.12.0.

### Behoben

- **Suche, falscher Datensatz auf der Seite:** Wer auf der Seite eines Mitglieds, eines Elternteils oder einer Bestellung über die Suche einen anderen Eintrag derselben Art öffnete, sah weiter den vorherigen. Jetzt lädt die Seite den gewählten Eintrag.
- **Suche, Treffer aus anderen Abteilungen:** Ein Treffer aus einer anderen Abteilung führte je nach Ausgangsseite zurück in die Liste statt zum Eintrag. Die Abteilung wechselt jetzt erst zusammen mit der Seite.

## [3.12.1] – 2026-12-25

### Hinweise zum Update

Keine Datenbankmigration, keine Änderung an Rollenvorlagen. Als root:

```bash
jfctl backup create
jfctl update --version 3.12.1
jfctl doctor
```

- Bestehende Kalender-Abos bleiben gültig. Google ruft Abos nur in größeren Abständen neu ab; Titel und Ort können deshalb erst nach einigen Stunden erscheinen.
- Wer von einer Version vor 3.12.0 aktualisiert, beachtet zusätzlich die Hinweise zu 3.12.0.

### Neu

- **Codes scannen in der Suche:** Kamera im Suchfenster oder Handscanner auf jeder Seite. Gehört der Code zu genau einem Eintrag, öffnet er sich sofort.

### Behoben

- **Kalender-Abo in Google Kalender (#95):** Die Termine sind nicht mehr als privat gekennzeichnet. Google zeigte deshalb nur „Beschäftigt“ statt Titel und Ort. Wer den abonnierten Kalender in Google mit anderen teilt, zeigt ihnen je nach Freigabe nun auch Titel und Ort.
- Inventar am Handy: Die Reiter **Artikel** und **Ausgabe** ragten rechts über den Bildschirm hinaus.

## [3.12.0] – 2026-12-25

Globale Suche, eine anpassbare Mitgliedertabelle, Rückmeldungen der Betreuenden mit Erinnerungen und Kalender-Abo, Urkunden und Serienbriefe aus eigenen Vorlagen sowie eine geführte SSO-Einrichtung.

### Hinweise zum Update

Datenbankmigrationen in `participation`, `training`, `servicebook`, `notifications`, `orders`, `settings_manager`, `users`, `members`, `membership` und `documents`. Neue Python-Abhängigkeiten `icalendar`, `docxtpl` und `python-pptx`. Als root:

```bash
jfctl backup create
jfctl update --version 3.12.0
jfctl doctor
```

**Für alle**

- **Geburtsdatum nur noch mit eigenem Recht:** Nach dem Update sehen es nur die Standardrollen Jugendwart, Abteilungsjugendwart und Jugendleiter; sie erhalten das neue Recht automatisch. Alle anderen sehen das Alter. Habt ihr eigene Rollen, kopierte Vorlagen oder Einzelrechte für die Jugendleitung, ergänzt dort **Mitglieder → Geburtsdatum**.
- **Rollenvorlagen** Jugendwart und Abteilungsjugendwart steigen auf Version 15: Bestehende Gruppen erhalten die Rechte für Dokumentvorlagen erst nach **Auf Standard zurücksetzen** und **Speichern** in den Rollenvorlagen.
- **Rückmeldungen, Erinnerungen und Kalender-Abo sind zunächst aus.** Nach dem Update fragt kein Dienst nach Rückmeldungen und niemand bekommt Erinnerungen, bis eine Abteilung oder die Organisation das unter Einstellungen → Dienste einschaltet. Ab sofort aktiv sind nur die aussagekräftigeren Push-Texte.
- **Erinnerungen** verschickt der vorhandene Push-Dienst, auch die per E-Mail. Er muss dafür laufen; ein neuer Zeitplan ist nicht nötig.
- **Kalender-Abo mit eigenem Reverse Proxy:** Die Adresse enthält ein Geheimnis. Der mitgelieferte Webserver maskiert sie im Protokoll; ein vorgelagerter Proxy muss den Pfad `/api/v1/calendar/` selbst maskieren. Siehe `docs/operations/session-auth.md`.
- **Globale Suche:** Das Update legt in der Datenbank die mitgelieferte PostgreSQL-Erweiterung `pg_trgm` und Suchindizes an. Ein neuer Dienst ist nicht nötig. Darf der Datenbankbenutzer bei einer selbst betriebenen Datenbank keine Erweiterung anlegen, läuft das Update trotzdem durch; die Suche findet dann keine Tippfehler.
- **Zweiter Faktor nach 30 Tagen:** Wer mit zweitem Faktor angemeldet ist, bestätigt ihn spätestens nach 30 Tagen erneut, ohne abgemeldet zu werden. Einstellbar von 1 bis 30 Tagen.
- Wer von einer Version vor 3.9.0 aktualisiert, beachtet zusätzlich die Hinweise zu 3.9.0 (und ggf. 3.8.0, 3.7.0, 3.6.0 und 3.5.1).

**Nur mit SSO**

- **Nur bei SSO mit „MFA des Providers anerkennen“:** Diese Einstellung muss jetzt zusätzlich auf dem Server freigeschaltet werden. Ohne Freischaltung brauchen betroffene SSO-Konten nach dem Update einen eigenen zweiten Faktor in JF-Manager. Direkt nach dem Update als root:

  ```bash
  jfctl config set OIDC_ALLOW_MFA_DELEGATION true
  jfctl restart
  ```

  Der Anmeldedienst muss außerdem `auth_time` im ID-Token liefern, und Verwaltungskonten geben dort bei jeder Anmeldung den zweiten Faktor neu ein. Voraussetzungen je Anmeldedienst: `docs/operations/session-auth.md`.
- **SSO-Konten nach 30 Tagen neu anmelden:** Sie gehen spätestens dann wieder zum Anmeldedienst, auch in laufenden Sitzungen. Einstellbar von 1 Stunde bis 30 Tagen.
- **SSO: Abmeldeadresse eintragen (empfohlen).** Damit eine Abmeldung beim Anmeldedienst auch JF-Manager erreicht, dort die Adresse aus **Einstellungen → OIDC / SSO** eintragen. Bei authentik vorher die Sessionsdauer prüfen: Ab Werk endet dort jede Sitzung nach einem Tag, und dann auch die in JF-Manager. Anleitung im Handbuch unter „Single Sign-On mit Keycloak oder authentik“.
- **SSO-Konten ohne eigenen zweiten Faktor** bestätigen sensible Aktionen jetzt mit einer echten neuen Anmeldung beim Anmeldedienst. Eine stille Wiederanmeldung reicht nicht mehr.

**Nur mit Mitgliedschaftsverlauf und Jahresmeldung**

- Habt ihr eine Einsatzabteilung als eigene Abteilung, stellt für sie einmalig unter **Mitglieder → Jahresmeldung → Organisation** die Art **Einsatzabteilung** ein.
- Danach falsche Zu- und Abgänge aus früheren Abteilungswechseln prüfen. Der erste Befehl zeigt sie nur an, der zweite korrigiert sie:

  ```bash
  jfctl admin check-memberships
  jfctl admin check-memberships --fix
  ```

### Neu

- **Globale Suche:** Mit **Strg K**, über das Feld in der Kopfzeile oder am Handy unten über **Suche** findet ihr Mitglieder, Eltern, Inventar, Seiten und Aktionen. Treffer der aktuellen Seite stehen oben, Treffer aus anderen Abteilungen getrennt darunter, sofern das Recht dort gilt. Vorschau und Aktionen richten sich nach den Rechten. Am Handy ersetzt **Suche** den Punkt **Alle Module**; alle Module öffnet das Menü oben links.
- **Rückmeldung der Betreuenden (#57):** Betreuende sagen unter „Meine Dienste“ zu oder ab, auf Wunsch mit Pflichtgrund. Planende sehen Zusagen, Absagen und offene Antworten bei den Meldungen, tragen mündliche Antworten nach und übernehmen Absagen bei der Anwesenheit als entschuldigt. Gefragt werden Personenkreise wie „Führung“ oder einzelne Personen.
- **Automatische Erinnerungen (#57):** Zeitpunkte je Organisation, Abteilung oder Dienst, getrennt für Personen ohne Rückmeldung und für alle, die kommen. Mit Nachtruhe und je Person abschaltbar. Auch Eltern und Mitglieder werden erinnert.
- **Dienste nur für ausgewählte Personen (#57):** Solche Dienste sind für andere weder im Kalender noch im Dienstbuch, in Auswertungen oder Mitteilungen zu finden. Planende der Abteilung sehen sie.
- **Kalender-Abo (#57):** Betreuende abonnieren ihre Dienste mit eigenem Status in der Kalender-App. Die geheime Adresse gilt nur lesend, wird nur als Hash gespeichert, einmal angezeigt und ist je Gerät widerrufbar. Der Schalter der Organisation ist standardmäßig aus.
- **Zweiter Faktor über den eigenen Anmeldedienst (#77):** Keycloak (Stufen, `acr`) und authentik (Verfahren, `amr`) können den zweiten Faktor für SSO-Konten übernehmen. JF-Manager legt weiter fest, wer ihn braucht, und prüft den Nachweis. Verwaltungskonten brauchen ihn bei jeder Anmeldung.
- **Einstellbare Zeiten (#77):** Unter Einstellungen → Sicherheit → Sitzungen stehen jetzt auch die Wiederholung des zweiten Faktors und die Dauer einer Bestätigung (1 bis 15 Minuten).
- `OIDC_SUPERUSER_FROM_CLAIM=false` verhindert, dass die Admin-Gruppe des Anmeldedienstes Superuser erzeugt. Der Standard bleibt vorerst `true`.
- **Bestätigung beim Anmeldedienst im eigenen Fenster (#77):** SSO-Konten bestätigen sensible Aktionen in einem Popup. Eingaben bleiben erhalten, und die Aktion läuft danach von selbst weiter. Blockiert der Browser das Fenster, geht es weiterhin mit Seitenwechsel.
- **Abmelden beim Anmeldedienst wirkt in JF-Manager (#77):** Meldet Keycloak oder authentik eine beendete Sitzung, endet sie auch in JF-Manager. Bei authentik genügt dafür das Deaktivieren des Kontos, bei Keycloak müssen zusätzlich dessen Sitzungen abgemeldet werden.
- **SSO-Einrichtung mit Assistent (#77):** Unter Einstellungen → OIDC / SSO führt JF-Manager in sieben Schritten durch die Einrichtung, mit Anleitung für den gewählten Anmeldedienst und Werten zum Kopieren. Er prüft die Verbindung und zeigt in einer Probeanmeldung, was ankommt, ohne ein Konto anzulegen. Den zweiten Faktor übernimmt der Anmeldedienst erst nach zwei bestandenen Prüfungen.
- Das Handbuch führt mit Bildern durch die SSO-Einrichtung mit Keycloak und authentik.
- „Angemeldete Geräte“ zeigt, ob eine Sitzung mit zweitem Faktor bestätigt ist.
- **Wechsel in die Einsatzabteilung:** Wechselt ein Mitglied aus der Jugend nur noch in eine Abteilung der Art „Einsatzabteilung“, zählt das in der Jahresmeldung als „Abgang in die Einsatzabteilung“ und braucht keinen Grund.
- **Falsche Zu- und Abgänge entfernen:** Der Reiter **Mitgliedschaft** hat dafür eine Aktion mit Rückfrage. Bei einem Abgang ohne Grund lässt sich dort auch „Übertritt in die Einsatzabteilung“ wählen.
- Die Jahresmeldung weist auf Mitglieder mit Status „Ausgetreten“ oder „Übergetreten“ ohne Austrittsdatum hin und kennzeichnet Wechsel in eine andere Abteilung.
- **Urkunden und Serienbriefe aus Word- und PowerPoint-Vorlagen (#71):** In der Mitgliederliste lassen sich Mitglieder ankreuzen; **Dokument erstellen** füllt eine DOCX- oder PPTX-Vorlage für die Auswahl oder alle Treffer und liefert eine gemeinsame Datei im selben Format. Vorlagen gelten für eine Abteilung oder die ganze Organisation, nutzen Platzhalter wie `{{ vorname }}` samt Zusatzfeldern und können Eltern, ausgeliehenes Material, Qualifikationen und Sonderaufgaben als Liste oder Tabelle ausgeben. Das Profilbild erscheint, wo ein Bild mit dem Alternativtext `{{ foto }}` steht. Beispiele für Brief und Urkunde, eine Demo mit allen Möglichkeiten und eine Übersicht der Platzhalter liegen bei. Es gelten die Rechte und das Protokoll des Mitgliederexports. Das Handbuch hat dazu eine eigene Seite mit Bildern. Die Demodaten enthalten eine Urkunde für alle und einen Elternbrief.
- **Mitgliedertabelle nach Maß (#70):** Spalten lassen sich einblenden, ausblenden und per Ziehen sortieren, auch auf dem Telefon. Zur Wahl stehen unter anderem Alter, Kontaktdaten, Eltern, Zusatzfelder und einzelne Qualifikationen. Jede eingeblendete Spalte bringt ihren Filter mit, etwa Alter von bis. Qualifikationen lassen sich gemeinsam filtern: mehrere auswählen, mindestens eine oder alle, und dazu gültig, fehlt oder abgelaufen, abgelaufen oder „läuft in den nächsten … Tagen ab“.
- **Eigene Ansichten (#70):** Spalten, Filter und Sortierung lassen sich unter einem Namen speichern. „Standard“, „Übungsplanung“ und „Kontakte“ sind fertige Vorlagen. Suchtexte werden nie gespeichert.
- **Ansichten für die Abteilung freigeben (#70):** Jugendwarte und Abteilungsjugendwarte geben Ansichten für alle in ihrer Abteilung frei. Das neue Recht **Ansichten und Handykarten** erhalten diese beiden Standardrollen beim Update automatisch; eigene Rollen ergänzt ihr bei Bedarf unter **Mitglieder**.
- **Mitgliederliste am Telefon (#70):** Aktive Filter stehen als antippbare Leiste über der Liste, jeder Filter öffnet sich einzeln und zeigt sofort die Trefferzahl. Welche ein oder zwei Angaben unter dem Namen stehen, lässt sich für alle und je Abteilung festlegen.

### Verbessert

- **Mitgliederliste (#70):** Sortieren nach Alter geht jetzt auch auf dem Telefon. Statt des Geburtstags steht im Standard das Alter; mit dem Recht **Geburtsdatum** lässt sich die Spalte einblenden.
- **Mitgliederexport (#70):** Exportiert auf Wunsch nur die aktuellen Treffer, mit den Spalten der Ansicht. Bisher enthielt die Datei trotz Filter immer alle Mitglieder.
- **Datenschutz beim Geburtsdatum:** Das neue Recht **Geburtsdatum** entscheidet, wer das genaue Datum sieht. Ohne das Recht liefert der Server nur das Alter, auch in Exporten, Dokumenten, Filtern, Sortierung und Portalverwaltung. Beim Anlegen lässt sich das Datum weiterhin eintragen.
- **Push-Mitteilungen mit Inhalt (#57):** Mitteilungen nennen Titel, Datum und Beginn des Dienstes und öffnen ihn direkt. Namen stehen nie darin. Wer keine Titel auf dem Sperrbildschirm möchte, schaltet sie unter Einstellungen → Dienste für die Organisation ab.
- **Datenschutz:** Kurztexte und der Grund „Krankheit“ werden auch bei Betreuenden 90 Tage nach dem Dienst gelöscht. Die Datenauskunft enthält eigene Zu- und Absagen, Anwesenheiten, Personenkreise und Kalender-Abos (ohne Adresse).
- **Sicherheit:** `axios` auf 1.23.0 angehoben (Meldung GHSA-6746-99mh-37fc).

### Behoben

- **OIDC-Einstellungen ließen sich nicht speichern:** Seit 3.0.1 lehnte der Server das Formular unter Einstellungen → OIDC / SSO ab.
- **Mitgliedersuche:** Die Suche fand auch Treffer in E-Mail-Adresse und Ausweisnummer, wenn das Recht für diese Angaben fehlte. Jetzt sucht sie dort nur bei Mitgliedern, deren Angaben man sehen darf.
- **Statusfilter:** Der Filter blieb für Rollen ohne das Recht „Mitgliedsstatus“ leer, darunter Jugendwart. Wer Mitglieder sieht, kann jetzt nach ihrem Status filtern.
- **Schwimmfähigkeit:** Der Filter der Schnittstelle verrät die Angabe nicht mehr ohne das passende Recht.
- **Listenexport:** Spalten mit Kontaktdaten, Bemerkungen, Ausweisnummer und Schwimmfähigkeit bleiben leer, wenn das Recht dafür fehlt. Bisher galt das nur im Mitgliederexport.
- `jfctl config set` lehnte `MFA_REQUIRED_FOR_MEMBER_DATA` und die Zeiten für Verwaltungskonten ab, obwohl die Anleitung sie nennt.
- **Jahresmeldung und Mitgliedschaftsverlauf (#80):** Ein Austritt zählt nur noch in der Abteilung, in der das Mitglied zuletzt war, und nur einmal. Bisher meldete eine frühere Abteilung denselben Austritt noch einmal ohne Grund.
- Aktive Mitglieder erscheinen nicht mehr als abgegangen, wenn ihre Abteilung entfernt und wieder eingetragen wurde.
- Eine geänderte Abteilung erzeugt bei ausgetretenen Mitgliedern keinen zweiten Abgang mehr.

### Sicherheit

- Eine SSO-Anmeldung aus bestehender Sitzung beim Anmeldedienst galt bisher als frische Bestätigung für sensible Aktionen. Jetzt prüft JF-Manager den Zeitpunkt der Anmeldung.
- Änderungen an Sicherheitszeiten und an Superuser-/Staff-Rechten durch SSO stehen im Sicherheitslog.

### Tests

- Neue Endpunkte für anonym, fehlendes Recht, fremde Abteilung, Portalkonto und berechtigt. Ein Konto mit Leserecht ruft jeden lesenden Endpunkt auf und findet verborgene Dienste nirgends. Erinnerungen mit fester Uhr (Nachtruhe, Zeitumstellung, Verschiebung, Ausfall, zwei Worker). Kalenderdatei wieder eingelesen, Widerruf, Ablauf, Drosselung und maskierte Protokolle geprüft.
- Browser: Rückmeldung, Erinnerung, verborgener Dienst und Kalender-Abo in Desktop- und Handyansicht (`scripts/e2e/duties.cjs`, Ergebnis in `docs/planning/duties-browser-acceptance.md`).
- Anmeldung, Bestätigung, Wiederholung, Manipulation und der Einrichtungsassistent im Browser gegen echte Keycloak- und authentik-Server (`make sso-test`).
- Austritt vor, mit und nach einem Abteilungswechsel, Rückkehr, Wechsel in die Einsatzabteilung, Altdaten und Prüflauf; Entfernen von Einträgen für anonym, fehlendes Recht, fremde Abteilung und berechtigt.
- Neue Backend-Tests für Rechte, Prüfung und Zusammenführung der Vorlagen, ein Komponententest für den Dialog und die Browserabnahme `scripts/e2e/documents.cjs`.

## [3.11.0] – 2026-12-20

### Hinweise zum Update

Datenbankmigrationen `members.0044` bis `members.0046`. Jedes Mitglied behält seine bisherige Gruppe; sie wird in die neue Mehrfachzuordnung übernommen. Ohne weitere Einstellung gilt wie bisher „eine Gruppe pro Abteilung“. Keine Änderung an Rollenvorlagen. Als root vorher eine Sicherung anlegen:

```bash
jfctl backup create
jfctl update --version 3.11.0
jfctl doctor
```

- **API-Änderung für eigene Skripte:** Mitglieder liefern `groups` (Liste) statt `group`/`group_id`. Schreibzugriffe senden `groups` als Liste von IDs. Betroffen sind außerdem die Personendaten im Portal, Kontoverknüpfungen und die Anmeldeliste der Teilnahme (`group_ids`). Details in `docs/api/reference.md`.
- Wer von einer Version vor 3.9.0 aktualisiert, beachtet zusätzlich die Hinweise zu 3.9.0 (und ggf. 3.8.0, 3.7.0, 3.6.0 und 3.5.1).

### Neu

- **Mitglieder in mehreren Gruppen (#76):** Ein Mitglied kann jetzt mehreren Gruppen angehören, etwa „Dienstbetrieb“ und „Leistungsspange“. Ob das erlaubt ist, legst du unter Einstellungen → Mitglieder → Gruppen pro Abteilung fest, mit einem Standard für die Organisation. Ohne Einstellung bleibt es bei einer Gruppe. Zurück auf „nur eine Gruppe“ geht erst, wenn niemand mehr in mehreren Gruppen ist; die Einstellung nennt dann die betroffenen Mitglieder (Namen nur für Konten, die die Mitglieder sehen dürfen).
- **Gruppenübersicht:** Ziehen fügt eine Gruppe hinzu, Shift + Ziehen verschiebt, ✕ entfernt aus dieser Gruppe. Beim Ziehen zeigt eine Vorschau, was das Loslassen bewirkt, und erinnert an Shift. Das Menü an jeder Karte setzt Gruppen per Häkchen und ist per Tastatur bedienbar. Ein Chip zeigt die weiteren Gruppen. Im Mitgliederformular gibt es eine Mehrfachauswahl, wo die Abteilung das erlaubt.
- **Übungen und Teilnahme:** Ausbildungsdienste erreichen jedes Mitglied, das in mindestens einer gewählten Gruppe ist, und laden es trotzdem nur einmal ein. Teilnahmeregeln zu Gruppen berücksichtigen alle Gruppen eines Mitglieds. Der Übungsplaner warnt, wenn Mitglieder in zwei gleichzeitig eingeplanten Gruppen sind.
- Mitgliederliste, Filter, Statistik, Excel-Export, Listen-PDF, Dienstbuch-Anmeldungen, Bestellungen und Portal zeigen alle Gruppen. Die Spond-Synchronisation ersetzt die Gruppe im Einzelmodus wie bisher und fügt im Mehrfachmodus nur hinzu.

### Behoben

- Im Mitgliederformular ließ sich die Gruppe nicht leeren; beim Speichern blieb die alte Gruppe stehen.

### Tests

- Migration hin und zurück; Gruppen-Service (Einzel- und Mehrfachmodus, fremde Abteilung, Verschieben); neue Endpunkte für anonym, fehlendes Recht, fremde Abteilung und berechtigt; Einstellung mit Versionskonflikt und Konfliktliste mit Namen bzw. nur Anzahl. Ein Mitglied in zwei Gruppen wird von Diensten beider Gruppen erfasst und nur einmal benachrichtigt.
- Browser: Gruppenübersicht, Kartenmenü, Mitgliederformular, Einstellung mit Konfliktdialog, Rechte und Handyansicht (`scripts/e2e/groups.cjs`, Ergebnis in `docs/planning/groups-browser-acceptance.md`).

## [3.10.1] – 2026-12-19

### Hinweise zum Update

Keine Datenbankmigration, keine Änderung an Rollenvorlagen. Als root:

```bash
jfctl backup list
jfctl update --version 3.10.1
jfctl doctor
```

- Wer von einer Version vor 3.9.0 aktualisiert, beachtet zusätzlich die Hinweise zu 3.9.0 (und ggf. 3.8.0, 3.7.0, 3.6.0 und 3.5.1).

### Behoben

- **PDF-Vorschau in Produktion (#75):** Die Dateivorschau zeigte PDFs nicht an, etwa Anhänge an Übungen im Handout. Die Sicherheitsrichtlinie (CSP) der Installation blockierte das Laden der Datei in die PDF-Ansicht. Die Vorschau übergibt die Datei jetzt direkt, die Sicherheitsrichtlinie bleibt unverändert streng. Weiterhin gilt: Jeder Abruf eines Anhangs braucht eine Anmeldung mit dem Recht, die Übung zu lesen; ein Link allein reicht nicht.

### Tests

- Browser: Übungsanhänge für Betreuer (mit „Übungsanhänge“ lesen), Jugendleiter und Abteilungsjugendwart – PDF im Handout öffnen und gezeichnet sehen, bytegleich herunterladen, alle Dateiadressen der API; ohne Anmeldung, ohne Übungsrecht und für eine fremde Abteilung keine Datei. Lauf auch gegen den gebauten Stand mit der CSP aus `nginx.conf`.
- PDF-Ansicht: pdf.js bekommt nie eine Adresse, verständliche Meldung bei unlesbarem PDF.

## [3.10.0] – 2026-12-15

### Hinweise zum Update

Als root:

```bash
jfctl backup list
jfctl update --version 3.10.0
jfctl doctor
```

Migration `training.0012_library_block_material` (Lernziel, Sicherheitshinweise und Materialbedarf an Bibliotheksbausteinen; bestehende Bausteine bleiben unverändert). Keine Änderung an Rollenvorlagen.

- Wer von einer Version vor 3.9.0 aktualisiert, beachtet zusätzlich die Hinweise zu 3.9.0 (und ggf. 3.8.0, 3.7.0, 3.6.0 und 3.5.1).

### Neu

- **Übungsbibliothek neu gestaltet:** zentrale Suche über Titel, Inhalt, Tags, Kategorie und Material, Kategorie-Chips und Filter für Dauer, Tags, Verwendung und Herkunft mit Trefferzahlen, Karten- oder Listenansicht, Sortierung nach letzter Verwendung. Ein Baustein öffnet sich zum Lesen (mit Verwendungen); Bearbeiten hat eine eigene Seite. Kategorien, Tags und Import/Export liegen unter **Verwalten**.
- **Ein Formular für Bausteine:** Bibliothek und Planer bearbeiten dieselben Felder. Bibliotheksbausteine haben jetzt Lernziel, Sicherheitshinweise und Material; beim Einplanen werden sie mitkopiert. In der Bibliothek lassen sich nur zentrale Inventarartikel verknüpfen, alles andere bleibt Freitext.

### Behoben

- **Planer:** Die Bibliotheksauswahl im Planer filterte nicht nach Tags (`tags` statt `tag`).

### Tests

- Bibliothek: Suche über alle Felder, Facetten mit Trefferzahlen, Sortierung nach letzter Verwendung (nie verwendete Bausteine zuletzt, auch auf PostgreSQL), Material nur aus zentralen Artikeln, Übernahme von Lernziel, Sicherheitshinweisen und Material in den Plan; Rechte anonym, fehlendes Recht, fremde Abteilung, berechtigt und Abteilungsredaktion. Browser: Liste, Suche, Lesen, Verwalten und Anlegen auf Desktop und Handy.

## [3.9.2] – 2026-12-15

### Hinweise zum Update

Keine Datenbankmigration, keine Änderung an Rollenvorlagen. Als root:

```bash
jfctl backup list
jfctl update --version 3.9.2
jfctl doctor
```

- Wer von einer Version vor 3.9.0 aktualisiert, beachtet zusätzlich die Hinweise zu 3.9.0 (und ggf. 3.8.0, 3.7.0, 3.6.0 und 3.5.1).

### Geändert

- **Zurück in den richtigen Monat.** Der Link „Ausbildung“ im Planer führt jetzt in den Kalendermonat der bearbeiteten Übung statt in den aktuellen Monat.
- **Titel direkt im Planer ändern.** Ein Klick auf den Titel einer Übung macht ihn bearbeitbar; Enter oder Wegklicken übernimmt, Esc bricht ab. Die Änderung wird wie die übrigen Planänderungen mit „Speichern“ übernommen. Nur wer den Plan bearbeiten darf, kann den Titel ändern.

### Behoben

- **Ausgetretene Mitglieder in der Statistik (#66):** Die Statistik unter **Mitglieder** und die Kachel **Mitglieder** auf dem Dashboard zählten ehemalige Mitglieder mit: Mitglieder mit vergangenem Austrittsdatum, mit Status „Ausgetreten“ oder „Übergetreten“ und anonymisierte Mitglieder. Beide zählen jetzt nur aktuelle Mitglieder, nach derselben Regel wie die Meldungen im Dienstbuch; wer heute austritt oder ein Austrittsdatum in der Zukunft hat, zählt noch mit. Der Kopf der Statistik zeigt die Zahl der aktuellen Mitglieder statt der Zahl der Listeneinträge. Die Mitgliederliste zeigt Ausgetretene weiterhin, als ausgetreten markiert.

### Tests

- Mitglieder-Statistik und Dashboard-Kachel: alle Austrittsvarianten, fremde Abteilung, fehlendes Recht, nicht angemeldet.
- Planer: Monat aus `?month=` im Kalender.

## [3.9.1] – 2026-12-15

### Hinweise zum Update

Keine Datenbankmigration, keine Änderung an Rollenvorlagen. Als root:

```bash
jfctl backup list
jfctl update --version 3.9.1
jfctl doctor
```

- Wer von einer Version vor 3.9.0 aktualisiert, beachtet zusätzlich die Hinweise zu 3.9.0 (und ggf. 3.8.0, 3.7.0, 3.6.0 und 3.5.1).

### Behoben

- **Anhänge im Handout (#67):** Wer das Handout einer Übung länger als fünf Minuten offen hatte, konnte Anhänge nicht mehr öffnen; im Browser wie auf dem Handy passierte beim Klick nichts. Anhang-Links gelten jetzt 12 Stunden, Anmeldung und Rechte werden weiterhin bei jedem Abruf geprüft. Anhänge im Handout, an Mitgliedern und an Qualifikationen öffnen in einer neuen Dateivorschau (PDFs und Bilder, auch mobil) mit **Herunterladen** und **In neuem Tab öffnen**; Ladefehler werden angezeigt statt still zu scheitern.
- **Sicherheitsupdate Frontend:** Vite 7.3.8 gegen die Lücke im Dev-Server (GHSA-p4f5-76q4-ffq7 / CVE-2026-140097). Ausgelieferte Installationen nutzen den Dev-Server nicht und waren nicht betroffen; das Update betrifft Entwicklungsumgebungen mit `npm run dev`.

### Tests

- Anhänge: abgelaufene Links, entzogene Rechte, Abmeldung; Öffnen und Herunterladen in der Dateivorschau.

## [3.9.0] – 2026-12-13

### Hinweise zum Update

Als root:

```bash
jfctl backup list
jfctl update --version 3.9.0
jfctl doctor
```

Migrationen `members.0042_parent_notes`, `members.0043_encrypt_event_notes` (vorhandene Eintragstexte werden als Absätze übernommen und verschlüsselt) und `orders.0020_email_template_parent_note`. Rollenvorlagen Jugendwart und Abteilungsjugendwart auf Version 12: Bestehende Gruppen erhalten Einträge und das neue Recht „Elternrückmeldungen“ erst nach **Auf Standard zurücksetzen** und **Speichern** in den Rollenvorlagen. Für Rückmeldungen am Dienst je Abteilung einen Eintragstyp mit **Für Eltern** anlegen (z. B. „Rückmeldung Eltern“).

- Wer von einer Version vor 3.8.0 aktualisiert, beachtet zusätzlich die Hinweise zu 3.8.0 (und ggf. 3.7.0, 3.6.0 und 3.5.1).

### Neu

- **Rückmeldungen für Eltern (#58):** An der Anwesenheit eines Dienstes schreiben Betreuende am Handy eine Rückmeldung zu einem Kind. Eltern bekommen Push und E-Mail ohne den Text und lesen ihn im Elternportal unter **Rückmeldungen**, verbunden mit dem Dienst. Im Profil des Kindes zeigt der Reiter **Einträge** den Verlauf (Filter **Für Eltern**), am Dienst die Anzahl. Jeder Eintrag lässt sich für Eltern sichtbar machen; ein Eintragstyp kann das voreinstellen. Texte sind formatierbar (ohne Bilder), bearbeitbar und löschbar. Benötigt das neue Recht **Elternrückmeldungen**; ohne es sind solche Einträge nicht sichtbar. Eltern schalten diese Nachrichten unter **Profil → Mitteilungen** getrennt ab.
- **Verschlüsselte Einträge:** Texte von Einträgen für Eltern liegen immer verschlüsselt in der Datenbank, interne Einträge standardmäßig auch (Einstellung **Datenschutz → Aufbewahrung und Verschlüsselung**). Betreuende blenden Texte für Eltern nach Bestätigung wie bei Gesundheitsangaben ein; Schreiben, Einblenden und Löschen werden protokolliert und stehen in der Datenauskunft. Verschlüsselte Texte sind in der Suche nicht auffindbar.

### Tests

- Elternrückmeldungen: anonym, fehlendes Recht, fremde Abteilung, berechtigt; Verschlüsselung, Bestätigung, Protokoll, einmalige und abschaltbare Benachrichtigung, Bereinigung von Bildern und Skripten, Portal nur für eigene Kinder, Umschalten der Verschlüsselung. Browserszenario `feedback` vom Schreiben am Handy bis zum Lesen im Portal.

## [3.8.0] – 2026-12-12

### Hinweise zum Update

Eine Datenbankmigration (`admissions.0006_seal_decision_revoked`, neue Siegelart „Beschluss aufgehoben“); `jfctl update` führt sie aus. Keine Änderung an Rollenvorlagen. Als root:

```bash
jfctl backup list
jfctl update --version 3.8.0
jfctl doctor
```

- Wer von einer Version vor 3.7.0 aktualisiert, beachtet zusätzlich die Hinweise zu 3.7.0 (und ggf. 3.6.0 und 3.5.1).
- Native Installationen in einem Debian-LXC haben teils eine Datenbank mit dem Zeichensatz SQL_ASCII statt UTF8. Nach dem Update meldet `jfctl doctor` das, macht einen Probelauf und bietet die Umstellung an (vorher wird automatisch gesichert, die Anwendung ist einige Minuten nicht erreichbar). Docker-Installationen sind nicht betroffen.

### Neu

- **Anträge löschen:** Jugendwart, Abteilungsjugendwart und Superuser können einen Antrag in der Antragsansicht mit „Antrag löschen“ entfernen, etwa Testanträge oder Doppelungen. Der Hinweis vorher nennt Stand, Dateien, mitgelöschte Beschlüsse und den Voucher. Ist der Antrag schon übernommen, bleiben Mitglied, Eltern und Einwilligungen bestehen; der Dialog warnt, dass der unterschriebene Antrag als Nachweis der Einwilligungen danach fehlt, und empfiehlt vorher den versiegelten Export. Die Siegel bleiben erhalten; ein ausgedruckter Antrag lässt sich weiter prüfen, aber nicht mehr mit den Daten vergleichen.
- **Textbausteine verwalten:** Unter „Aufnahme → Textbausteine“ lassen sich Bausteine anlegen, bearbeiten und löschen (bisher nur per Schnittstelle). Bausteine der ganzen Organisation sind für Abteilungen nur lesbar. Verwendet ein Formularentwurf den gelöschten Baustein, behält er dessen Text als festen Text; veröffentlichte Versionen und eingereichte Anträge ändern sich nicht.

### Behoben

- **Speichern von Formularen mit „Straße, Hausnr.“ (#49):** Auf nativen Installationen mit einer Datenbank im Zeichensatz SQL_ASCII schlug das Speichern und Veröffentlichen von Aufnahmeformularen mit Umlauten fehl, ebenso die Suche nach Umlauten ohne Rücksicht auf Groß- und Kleinschreibung. `jfctl` legt Datenbanken jetzt immer als UTF8 an. `jfctl doctor` erkennt betroffene Installationen und stellt sie nach einem Probelauf auf UTF8 um; die alte Datenbank bleibt als Rückfall erhalten.
- **Sitzungen bearbeiten und löschen (#52):** Aufnahmesitzungen ließen sich nach dem Anlegen weder ändern noch löschen. Wer Sitzungen der Abteilung ändern darf (Jugendwart, Abteilungsjugendwart, Superuser), findet in der Sitzungsliste jetzt „Bearbeiten“ und „Löschen“. Hat eine Sitzung schon Beschlüsse, bleiben Abteilung, Datum und Protokoll fest, weil sie in den Beschlüssen versiegelt sind; Gremium und Notiz lassen sich weiter ändern. Beim Löschen einer Sitzung mit Beschlüssen zeigt ein Hinweis vorher, welche Beschlüsse aufgehoben werden und welchen Stand die Anträge danach haben. Die Anträge sind dann wieder offen, erscheinen erneut als Aufgabe und können neu beschlossen werden; die Aufhebung wird im Siegel des Antrags vermerkt. Ist ein Antrag schon als Mitglied übernommen oder danach erneut beschlossen, bleibt die Sitzung bestehen.
- **Ausgabe zentraler Artikel (#56):** Artikel, die für alle Abteilungen angelegt sind, ließen sich nur mit organisationsweitem Recht ausgeben; alle anderen bekamen „Kein Inventar-Ausgaberecht für diesen Artikel“. Wer in seiner Abteilung Ausgaben buchen darf, gibt zentrale Artikel jetzt aus zentralen Lagerorten an Mitglieder der eigenen Abteilung aus und nimmt sie wieder zurück. Zugang, Abgang, Umlagern und Aussortieren des zentralen Bestands sowie das Bearbeiten der Artikel bleiben bei der Organisation.

### Sicherheit

- Django auf 5.2.20 aktualisiert, um neun bekannte Sicherheitslücken zu schließen (dazu `sqlparse` 0.6.1).

### Tests

- Zeichensatz: Umstellung durch `jfctl doctor` gegen ein echtes PostgreSQL mit SQL_ASCII (neuer CI-Job), Probelauf, Abbruch und Rückfall; Umlaute und deutsche Straßennamen in Formularen, Anträgen, Übernahme und Mitgliedersuche.
- Anträge und Textbausteine löschen: anonym, fehlendes Recht, fremde Abteilung, zentrale Bausteine, Abteilungsjugendwart und Superuser; Dateien, Beschlüsse und Aufgaben gehen mit, Siegel und Mitglied bleiben, Entwürfe behalten den Text. Browserszenario `removal`.
- Sitzungen: anonym, ohne Änderungsrecht, fremde Abteilung, Abteilungsjugendwart und Superuser; versiegelte Felder, Aufhebung mit Siegelprüfung, wiederhergestellte Zurückstellung, übernommener Antrag.
- Zentrale Artikel: Ausgabe und Rücknahme durch die Abteilung, anonym, fehlendes Buchungsrecht, Mitglied einer fremden Abteilung (auch mit Organisationssicht), Bestand auf Abteilungslagerorten, andere Buchungsarten.

## [3.7.1] – 2026-12-11

### Hinweise zum Update

Keine Datenbankmigration, keine Änderung an Rollenvorlagen. Als root:

```bash
jfctl backup list
jfctl update --version 3.7.1
jfctl doctor
```

- Wer von einer Version vor 3.7.0 aktualisiert, beachtet zusätzlich die Hinweise zu 3.7.0 (und ggf. 3.6.0 und 3.5.1).
- Wessen Push-Mitteilungen nach einem App-Neustart verschwunden waren, aktiviert sie einmal neu im Profil; danach bleiben sie erhalten.

### Behoben

- **Ausgetretene Mitglieder im Dienstbuch (#50):** Bei neu angelegten Diensten standen ausgetretene Mitglieder in der Anwesenheitserfassung und unter den erwarteten Personen. Wer vor dem Diensttag ausgetreten ist (oder ohne Austrittsdatum den Status „Ausgetreten“ bzw. „Übergetreten“ hat), erscheint dort nicht mehr. Bereits erfasste Anwesenheiten bleiben sichtbar; alte Dienste ändern sich nicht.
- **Push-Mitteilungen nach App-Neustart (#51):** Wurde die App vom System beendet (vor allem unter iOS) oder lief die Sitzung ab, war das Push-Abo beim nächsten Start weg. Das Abo endet jetzt nur noch beim Abmelden. Meldet sich auf einem geteilten Gerät ein anderes Konto an, wird das Abo des vorherigen Kontos verworfen.
- **Fehlermeldung beim Speichern (#49):** Antwortete der Server mit einer HTML-Fehlerseite, zeigte die Oberfläche einen leeren roten Balken. Jetzt erscheint ein lesbarer Text mit HTTP-Status (z. B. „Formular konnte nicht gespeichert werden (HTTP 500)“); Strukturfehler des Formular-Editors werden ebenfalls angezeigt. Die Ursache des Speicherfehlers in der betroffenen Installation ist damit noch nicht behoben.

### Tests

- Dienstbuch: Austritt vor, am und nach dem Diensttag, Status ohne Austrittsdatum, bereits erfasste Anwesenheit.
- Push: Start mit noch ladender Sitzung, Abmelden, Sitzungsablauf, fremdes Abo auf geteiltem Gerät.
- Fehlermeldungen: HTML-Antwort, leere Antwort, Strukturfehler, Netzwerkfehler.

## [3.7.0] – 2026-12-10

### Hinweise zum Update

Eine Datenbankmigration (`departments.0007_personal_permission_set`, Einzelrechte je Abteilung); `jfctl update` führt sie aus. Keine Änderung an Rollenvorlagen. Als root:

```bash
jfctl backup list
jfctl update --version 3.7.0
jfctl doctor
```

- Wer von einer Version vor 3.6.0 aktualisiert, beachtet zusätzlich die Hinweise zu 3.6.0 und 3.5.1.
- Bestehende Rollen, Gruppen und Zuweisungen bleiben unverändert. Der Menüpunkt heißt jetzt **Benutzer & Rechte**; Lesezeichen auf `/roles` und `/role-templates` leiten dorthin weiter.
- Der Reiter **Berechtigungsgruppen** entfällt. Rechte, die bisher direkt an einer technischen Gruppe gepflegt wurden, bleiben wirksam; geändert werden sie künftig über die zugehörige Rollenvorlage oder als Einzelrecht.
- Den Rechtekatalog (Erklärungen zu jedem Recht) darf jede angemeldete Person lesen, damit „Was darf ich?“ auch ohne Verwaltungsrechte verständlich ist. Er enthält keine Personen- oder Abteilungsdaten.

### Neu

- **Benutzer & Rechte:** Benutzerverwaltung, Rollenzuweisung und Rollenvorlagen sind in einem Menüpunkt zusammengeführt (Reiter Benutzer · Abteilungen · Rollenvorlagen). Die bisherigen Seiten **Rollen und Rechte** und **Rollenvorlagen** leiten dorthin weiter.
- **Rollen je Abteilung auf einen Blick:** Bei jeder Person zeigt eine Tabelle alle Rollenvorlagen mal Abteilungen (plus „Ganze Organisation“). Rollen werden per Kästchen gesetzt oder entfernt, gesammelt geprüft und gespeichert. Rollen aus LDAP/OIDC sind erkennbar und bleiben unangetastet.
- **Einzelrechte:** Zusätzlich zu den Rollen lassen sich einzelne Rechte vergeben, wahlweise nur in einer Abteilung oder in der ganzen Organisation. Wer kein Superuser ist, kann nur eigene, nicht-administrative Rechte weitergeben.
- **Was darf diese Person?** Eine Übersicht setzt Rollen und Einzelrechte zusammen und zeigt je Recht und Abteilung, woher es kommt – inklusive ungespeicherter Änderungen. Jede Person sieht dort auch ihre eigenen Rechte.
- **Jedes Recht erklärt:** Ein Rechtekatalog beschreibt jedes Recht in Alltagssprache: was es erlaubt, was nicht, was es voraussetzt und ob es sensible Daten betrifft. Der Rollenvorlagen-Editor und die Einzelrechte nutzen ihn; Voraussetzungen werden automatisch mitgesetzt.
- **Rollenvorlagen-Editor überarbeitet:** gleiche Bedienung wie bisher (Bereiche aufklappen, Ansehen/Anlegen/Ändern/Löschen/Weitere/Alle), dazu Erklärung des gewählten Rechts direkt neben der Tabelle, Zählung sensibler Rechte, Änderungsleiste mit Anzahl betroffener Zuweisungen sowie Kopieren, Auf Standard zurücksetzen und Archivieren an einer Stelle.
- **Handbuch:** Das Kapitel „Rollen und Berechtigungen“ beschreibt die neue Seite mit aktuellen Bildern.

### Entfernt

- Der Reiter **Berechtigungsgruppen** in der Benutzerverwaltung. Rechte werden über Rollenvorlagen und Einzelrechte gepflegt.

## [3.6.4] – 2026-12-10

### Hinweise zum Update

Keine Datenbankmigration, keine Änderung an Rollenvorlagen. Als root:

```bash
jfctl backup list
jfctl update --version 3.6.4
jfctl doctor
```

- Wer von einer Version vor 3.6.0 aktualisiert, beachtet zusätzlich die Hinweise zu 3.6.0 und 3.5.1.
- „Benutzer löschen“ hieß bisher irreführend so und hat nur deaktiviert. Konten, die so „gelöscht“ wurden, sind weiterhin vorhanden und deaktiviert; ein Superuser kann sie jetzt über **Entfernen** löschen bzw. anonymisieren.

### Behoben

- **Benutzer entfernen (#46):** „Benutzer löschen“ in der Benutzerverwaltung hat das Konto nur deaktiviert, obwohl der Dialog „endgültig löschen“ versprach. Der Button heißt jetzt **Entfernen** und steht nur Superusern zur Verfügung (mit Step-up). Hängt nichts am Konto, wird es vollständig gelöscht. Verweisen Buchungen, Inventuren, Bestellungen, Dienstbuch- oder Ausbildungsdaten darauf, wird es sofort anonymisiert statt erst nach der Aufbewahrungsfrist: Name „Ehemaliges Konto“, Kontaktdaten, Rollen und Anmeldedaten sind weg, Benutzername und E-Mail werden frei, die Verläufe bleiben stimmig. Der Dialog sagt vorher, was passiert. Das eigene Konto und noch verknüpfte Portalzugänge sind ausgenommen. „Deaktivieren“ bleibt unverändert.

### Tests

- Entfernen von Benutzern: anonym, Benutzerverwaltung ohne Superuser, fehlender Step-up, eigenes Konto, verknüpfter Portalzugang, Löschen ohne Verweise, Anonymisieren mit Verweisen, freigegebener Benutzername.

## [3.6.3] – 2026-12-10

### Hinweise zum Update

Keine Datenbankmigration, keine Änderung an Rollenvorlagen. Als root:

```bash
jfctl backup list
jfctl update --version 3.6.3
jfctl doctor
```

- Wer von einer Version vor 3.6.0 aktualisiert, beachtet zusätzlich die Hinweise zu 3.6.0 und 3.5.1.
- Die Rechteprüfung für Aufnahmeformulare im Server war schon vorher korrekt: Änderungen ohne ausreichende Rechte wurden immer abgelehnt. Behoben ist die Darstellung in der Oberfläche.

### Neu

- **Aufnahmeformulare löschen (#44):** Formulare, mit denen noch niemand einen Antrag gestellt hat, lassen sich in der Liste, im Formular und unter „Zugang & Einstellungen“ löschen. Versionen und ausgegebene Voucher gehen mit; der Dialog nennt, wie viele Voucher ungültig werden. Formulare mit Anträgen bleiben erhalten und lassen sich über „Aktiv“ abschalten. Löschen darf, wer das Formular in seiner Abteilung ändern darf; Formulare der Organisation nur mit organisationsweitem Zugriff.

### Behoben

- **Aufnahmeformulare speichern (#44):** Mit einer Abteilungsrolle ließ sich ein Formular der ganzen Organisation scheinbar bearbeiten, jede Änderung wurde aber abgelehnt und blieb „ungespeichert“. Der Server meldet jetzt je Formular, was erlaubt ist; solche Formulare sind als „Nur lesbar“ gekennzeichnet und erklären, wer sie ändern darf. Die Liste zeigt, welche Abteilung im Switcher gewählt ist.
- **Formularliste:** „ungespeicherte Änderungen am Entwurf“ hieß in Wahrheit „noch nicht veröffentlicht“ – der Entwurf speichert sich selbst. Die Liste sagt jetzt „Entwurf mit unveröffentlichten Änderungen“ und nennt die Zahl der Anträge.
- **Builder am Handy:** Seite und Abschnitt entfernen fragen über einen eigenen Dialog statt über die Browser-Rückfrage, die manche In-App-Browser unterdrücken (dann passierte nichts). Speicherfehler und „Einstellungen gespeichert“ erscheinen als Meldung, die auch nach dem Scrollen sichtbar ist.
- Beim Anlegen und in den Einstellungen bietet der Builder „Ganze Organisation“ nur noch Personen mit organisationsweitem Zugriff an.

### Tests

- Browser-Regression `forms` in `scripts/e2e/regressions.cjs`: am Handy mit Touch und abgelehnter Browser-Rückfrage, Abteilungsrolle, Organisationsformular nur lesbar, Abschnitt entfernen, Formular löschen, Formular mit Antrag bleibt.

## [3.6.2] – 2026-12-10

### Hinweise zum Update

Keine Datenbankmigration. Als root:

```bash
jfctl backup list
jfctl update --version 3.6.2
jfctl doctor
```

- Wer von einer Version vor 3.6.0 aktualisiert, beachtet zusätzlich die Hinweise zu 3.6.0 und 3.5.1.
- Elternteile, deren Zugang vor dem Update beendet oder gelöscht wurde, lassen sich ohne weiteren Schritt erneut einladen: Das alte, deaktivierte Konto gibt Benutzername und E-Mail-Adresse beim Einladen frei.

### Behoben

- **Elternkonten löschen:** Nach dem Löschen eines Elternteils oder dem Beenden seines Portalzugangs blieben Benutzername und E-Mail-Adresse am deaktivierten Konto hängen; eine erneute Einladung mit derselben Adresse scheiterte mit „Mit dieser E-Mail-Adresse besteht bereits ein Konto“. Ein Portalkonto ohne verbleibenden Datensatz gibt beides jetzt sofort frei, alle Sitzungen enden, ein Passwort ist nicht mehr gesetzt. Das Konto selbst entfernt weiterhin der Aufbewahrungslauf. Gesperrte Zugänge und Verwaltungskonten behalten ihre Adresse.
- **Dienstbuch – Mitglieder im Team:** Ein Mitglied, das zugleich als Betreuer/in im Team geführt und dort erfasst ist, galt in der Anwesenheit weiter als offen, sodass der Dienst unter „Anwesenheit offen“ hängen blieb. Die Teilnehmerzeile ist jetzt mit „Als Betreuer/in erfasst – zählt hier nicht“ gesperrt und zählt weder in Fortschritt, offenen Einträgen noch Meldezahlen; die Übersicht und die Übernahme von Abmeldungen überspringen sie.

### Tests

- Browser-Regressionstest `scripts/e2e/regressions.cjs` für beide Fehler gegen die isolierte Demo (`backend/demo.py`), Anleitung in `scripts/e2e/README.md`.

## [3.6.1] – 2026-12-08

### Hinweise zum Update

Keine Datenbankmigration. Als root:

```bash
jfctl backup list
jfctl update --version 3.6.1
jfctl doctor
```

- Wer von einer Version vor 3.5.1 aktualisiert, beachtet zusätzlich die Hinweise zu 3.5.1 (Datenbankmigration, `jfctl backup create` nach dem Update, neue Rollenvorlagen) und 3.6.0.
- Eltern und Mitglieder, bei denen das Festlegen des Passworts fehlgeschlagen ist, nutzen ihren vorhandenen Einladungslink erneut. Bei den Fehlversuchen wurde kein Zugang angelegt; abgelaufene Einladungen lassen sich erneut senden.

### Behoben

- **Portal-Einladung annehmen:** Das Festlegen des Passworts über einen Einladungslink (Eltern- und Mitgliederportal) schlug mit PostgreSQL immer mit einem Serverfehler fehl. Konto, Verknüpfung, Einwilligungen und Annahme werden jetzt gemeinsam gespeichert; bricht ein Schritt ab, bleibt kein halbes Konto zurück, das die Einladung blockiert.

## [3.6.0] – 2026-12-06

### Hinweise zum Update

Keine Datenbankmigration. Als root:

```bash
jfctl backup list
jfctl update --version 3.6.0
jfctl doctor
```

- Die Content-Security-Policy erlaubt zusätzlich `'wasm-unsafe-eval'` (nur das Übersetzen von WebAssembly, kein JavaScript-`eval`). Wer die Richtlinie in einem eigenen Reverse Proxy nachbaut, ergänzt `script-src` entsprechend; sonst funktioniert der Kamera-Scanner auf iPhone und iPad nicht.
- Inventuren löschen dürfen Administratoren. Für andere Personen lässt sich das Recht **Inventur löschen** über eine eigene Rolle vergeben; die mitgelieferten Rollenvorlagen enthalten es nicht.

### Neu

- **Kamera-Scanner auf iPhone und iPad:** Safari bringt keinen eingebauten Barcode-Leser mit, deshalb ließen sich Etiketten und Artikelcodes in der Inventur dort nur eintippen. Wo der Browser keinen Leser hat, lädt die Anwendung jetzt einen mitgelieferten Leser (WebAssembly) vom eigenen Server.
- **Inventur löschen:** Eine versehentlich angelegte oder nicht mehr benötigte Inventur ließ sich nur abbrechen. Nicht gebuchte Inventuren können jetzt samt Zählungen gelöscht werden; gebuchte bleiben als Nachweis erhalten.
- **Inventar zeigt seinen Kontext:** Über dem Inventar steht, welches Inventar gerade gezeigt wird (eine Abteilung oder alle) und wer wofür zuständig ist. Die Lagerortliste markiert zentrale, fremde und geteilte Lagerorte.
- **Nachvollziehbare Zu- und Abgänge:** Im Mitgliedsformular lässt sich zu Eintritts- und Austrittsdatum angeben, wie sie zählen (Zugangsart, Abgangsart und Grund); vor dem Speichern zeigt das Formular, was erfasst wird. Bisher konnte ein geändertes Datum vom erfassten Verlauf abweichen, und die Jahresmeldung zählte solche Fälle als „neu“ oder „sonstige“. Die Vorschau der Jahresmeldung hat einen Reiter **Nachweis**, der jede Zeile auf die gezählten Mitglieder zurückführt; beim Festschreiben werden die Namen nicht mitgespeichert.

### Geändert

- **Einheitlicher Seitenrahmen:** Seiten hatten unterschiedliche Breiten, Abstände und Kopfzeilen, beim Wechsel sprang der Inhalt. Alle Seiten nutzen jetzt denselben Rahmen mit einheitlicher Kopfzeile und Zurück-Link; Einstellungen zeigen die Bereichsnavigation neben dem Inhalt. Kalender, Gruppen und Bibliothek nutzen große Bildschirme in voller Breite.
- **Inventur am PC und am Smartphone:** Die Zählweise musste bisher selbst gewählt werden, am PC erschien die schmale Smartphone-Ansicht. Die Inventur erkennt einen PC-Arbeitsplatz jetzt selbst, öffnet dort den Zählplatz und nutzt die Bildschirmbreite.
- **Rücknahme an den Ausgabeort:** Die Rücknahme schlug als Ziel den alphabetisch ersten Lagerort vor; zurückgegebene Artikel landeten so oft in einem Sammelordner wie „Ausgeliehen“ statt im Lager. Vorgewählt ist jetzt der Lagerort, aus dem der Artikel ausgegeben wurde (ohne gebuchte Ausgabe: der Lagerort mit dem größten Bestand des Artikels). Ordner, die nur persönliche Lagerorte gruppieren, stehen nicht mehr als Ziel zur Wahl.
- **Mitglieder in mehreren Abteilungen:** Wurde ein Mitglied mit einer weiteren Abteilung geteilt, konnte diese nichts auf das Mitglied ausgeben, weil der persönliche Lagerort nur der ersten Abteilung gehörte. Der persönliche Lagerort gilt jetzt für alle Abteilungen des Mitglieds; jede sieht und bucht dort nur ihr eigenes Material.
- **Abteilungswechsler im Inventar:** Artikel und Lagerorte richteten sich nach der gewählten Abteilung, Bestand und Verlauf nicht. Jetzt zeigen alle Bereiche das Material der gewählten Abteilung und das zentrale Material.

### Behoben

- **Bestand zu niedrig angezeigt:** Nach dem Wechsel der Abteilung lud die Lagerortansicht nur die ersten 100 Bestandszeilen, Summen je Lagerort und im Kopf des Inventars waren dann zu niedrig (z. B. 69 statt 95 Teile). Listen werden jetzt immer vollständig und in fester Reihenfolge geladen.
- **Inventur im dunklen Design:** Umschalter, Listen, Rahmen und Links verwendeten feste helle Farben und waren im Dark Mode schlecht lesbar.
- **Letzte Buchungen:** Die Inventar-Übersicht zeigte „Noch keine Buchungen“, solange der Verlauf nicht vorher geöffnet worden war.

## [3.5.1] – 2026-12-05

3.5.0 wurde nicht veröffentlicht: Der Release-Build ist an der Sicherheitsprüfung gescheitert. 3.5.1 enthält alles, was für 3.5.0 vorgesehen war, und die Korrekturen dazu.

### Hinweise zum Update

Mit Datenbankmigration (neue App „Inventur“, Buchungsart „Inventurkorrektur“, Freigabe von Lagerorten). Als root:

```bash
jfctl backup list
jfctl update --version 3.5.1
jfctl backup create
jfctl doctor
```

- `jfctl backup create` lädt nach dem Update Restic in der neuesten Version nach `/opt/jf-manager/tools/bin/restic` (Internetzugang zu `github.com` nötig). Ohne diesen Schritt passiert das bei der nächsten nächtlichen Sicherung. Vorhandene Sicherungen bleiben lesbar; ein System-Restic wird nicht entfernt. `jfctl doctor` zeigt „Restic … (von jfctl verwaltet)“.
- Die Rollenvorlagen **Inventarverwaltung (Abteilung/Organisation)** haben Version 3 (Inventur anlegen, prüfen und buchen). Unter **Rollenvorlagen** die neue Version übernehmen. Neue Vorlage **Inventurhelfer** für Personen, die nur zählen.

### Neu

- **Restic ohne Vorinstallation:** `jfctl` lädt das Sicherungsprogramm Restic selbst in der neuesten offiziellen Version (Prüfsumme der Release-Datei wird geprüft) und hält es bei `jfctl update` und `jfctl backup create` (geplante Sicherung höchstens wöchentlich) aktuell. Damit klappt die Installation auch auf NAS-Systemen und VMs ohne passende Paketquelle. Mit `JF_RESTIC=system` bleibt ein selbst installiertes Restic im Einsatz.
- **Inventur:** Bestand zählen und Abweichungen buchen. Gezählt wird auf dem Smartphone nach Lagerort oder nach Artikel (Tippen auf die Größe = +1, Zahlenblock für Stapel, Scan von Regal-Etiketten und Artikelcodes), auch ohne Verbindung. Blindzählung zeigt das Soll erst nach dem Zählen; Abweichungen werden direkt nachgezählt. Im Browser gibt es einen Zählplatz mit Tastaturbedienung, die Prüfung mit Gründen (Aussortieren, nachgeholte Ausgabe, Umlagerung, Inventurdifferenz) und das Buchen. Persönliche Lagerorte von Mitgliedern werden nicht gezählt.
- **Lagerorte teilen:** Im Lagerort-Dialog gibt es die Felder **Abteilung** (eine Abteilung oder zentral) und **Freigegeben für**. Freigegebene Abteilungen lagern und zählen dort ihr eigenes Material; ändern darf den Lagerort nur die besitzende Abteilung. Unterlagerorte übernehmen Abteilung und Freigabe. Abteilungen dürfen ihr Material jetzt auch auf zentrale Lagerorte buchen. Die Inventur zählt eigene, zentrale und freigegebene Lagerorte und dort jeweils nur das Material der eigenen Abteilung.

### Behoben

- **Backend-Image:** enthält jetzt alle aktuellen Debian-Sicherheitsupdates (u. a. `libpam`, `libzstd`), auch wenn das Basis-Image noch nicht nachgezogen ist.
- **Sicherheitsupdates Frontend:** `dompurify` 3.5.1 (auch im Code-Editor für E-Mail-Vorlagen), dazu aktualisierte Build-Werkzeuge (`cross-spawn`, `ws`, `typescript-eslint`).

### Dokumentation

- Handbuch: neue bebilderte Seite **Inventur**; Austritt erfassen, Mitgliedschaftsverlauf, DJF-Ausweis drucken, Zusatzangaben und „angelegt von“ bei den Mitgliedern; Bild zur Jahresmeldung; Dienst mit Termin im Ausbildungskalender. Die Seite **Aufnahme und Jahresmeldung** steht jetzt in der Navigation.

## [3.4.1] – 2026-11-25

### Hinweise zum Update

Keine Datenbankmigration. Als root:

```bash
jfctl backup list
jfctl update --version 3.4.1
jfctl doctor
```

- Die Rollenvorlagen **Jugendwart** und **Abteilungsjugendwart** haben Version 11 (Recht „Gemeinsame Bibliothek pflegen“). Unter Einstellungen › Rollen die neue Version übernehmen.
- E-Mails, die vor dem Update mit dem Fehler „Sender address is not allowed“ abgelehnt wurden, werden nicht automatisch erneut versendet. Mitglieder-Mails lassen sich im E-Mail-Verlauf erneut senden.

### Behoben

- **E-Mails aus dem Hintergrund** (Benachrichtigungen, Mitglieder-Mails, Bestellungen, Portal-Einladungen, Passwort-Rücksetzung) wurden mit dem Absender `webmaster@localhost` statt der eingestellten Absenderadresse verschickt und vom SMTP-Server abgelehnt. Die Test-Mail war nicht betroffen.
- **Übungsbibliothek:** Das Recht „Gemeinsame Bibliothek pflegen“ aus einer Abteilungsrolle wurde nicht berücksichtigt. Abteilungsrollen mit diesem Recht legen jetzt Bausteine an und bearbeiten ihre eigenen; fremde Bausteine ändern, löschen, importieren sowie Kategorien und Schlagwörter anlegen bleiben der Organisationsebene (z. B. Bibliotheksredaktion, Jugendwart).

## [3.4.0] – 2026-11-24

### Hinweise zum Update

Diese Version bringt das Datenschutz-Paket (DSGVO) und das neue Modul **Aufnahme**. Sie enthält Datenbankmigrationen; `jfctl update` führt sie aus. Als root:

```bash
# 1. Vor dem Update: Schlüssel für die Siegel der Aufnahmeanträge anlegen (einmalig, nie ersetzen)
grep -q '^ADMISSIONS_SEAL_KEY=' /etc/jf-manager/app.env || \
  echo "ADMISSIONS_SEAL_KEY=$(openssl rand -base64 32 | tr -d '\n')" >> /etc/jf-manager/app.env

# 2. Update
jfctl backup list
jfctl update --version 3.4.0

# 3. Nach dem Update: neuen Wartungstimer (nächtlicher Datenschutz-Löschlauf) einrichten, prüfen
jfctl maintenance install-timers
jfctl doctor
```

- **Zwei-Faktor-Anmeldung wird Pflicht für alle Konten, die Mitgliederdaten lesen dürfen.** Betroffene Konten werden bei der nächsten Anmeldung durch die Einrichtung geführt. Bitte vorher ankündigen. Übergangsweise abschaltbar mit `MFA_REQUIRED_FOR_MEMBER_DATA=false` in `/etc/jf-manager/app.env`.
- **Rollenvorlagen haben neue Versionen** (Jugendwart und Abteilungsjugendwart Version 10, weitere Vorlagen mit neuen Feldrechten). Unter Einstellungen › Rollen die neuen Versionen übernehmen. Bis dahin behält eine Datenmigration die bisherige Sichtbarkeit der Mitgliederfelder bei.
- Ohne `ADMISSIONS_SEAL_KEY` werden Siegel aus dem `DJANGO_SECRET_KEY` abgeleitet; wechselt dieser, gelten alle bisherigen Siegel als ungültig. Darum Schritt 1 vor dem ersten Aufnahmeantrag.
- Neue Pflichtangaben für den Betrieb nach dem Update: Impressum und Datenschutzerklärung unter Einstellungen › Datenschutz anlegen und veröffentlichen. Ein Aufnahmeformular lässt sich erst danach veröffentlichen.
- Mitgliedsstufen haben jetzt eine Kategorie (Antrag, Probezeit, Aktiv, Passiv, Ausgetreten, Übergetreten). Bestehende Stufen stehen auf „Aktiv“; unter Einstellungen › Mitglieder › Mitgliedstatus einmal richtig zuordnen, sonst zählt die Jahresmeldung falsch.
- Für die Jahresmeldung einmalig die Bewegungen der bestehenden Mitglieder aus dem Eintrittsdatum erzeugen: `jfctl manage backfill_membership_events` (bzw. `python manage.py backfill_membership_events`).

### Neu

- **Aufnahme: digitaler Aufnahmeantrag.** Eigenes Modul unter „Aufnahme“ mit Anträgen, Formularen, Vouchern und Sitzungen.
  - **Formular-Baukasten** mit Drag & Drop, Seiten als Schritte, Bearbeitung direkt am Element und Handy-Vorschau. Die Bausteine sind nach Ziel sortiert (Mitgliedsdaten, Zusatzfelder, Personen und Rechtliches, Inhalt); was es nur einmal geben darf, wird nach dem Einfügen ausgegraut. Jede Angabe landet bei der Übernahme am Mitglied. Einwilligungsarten und Zusatzfelder lassen sich direkt im Baukasten anlegen. Vorlage „Jugendfeuerwehr“ nach dem üblichen Papierantrag.
  - **Zugang:** Formulare einer Abteilung oder der ganzen Organisation. Nur mit Einmal-Code (Voucher mit QR-Code und Karte als PDF) oder zusätzlich öffentlich über einen Link mit QR-Code; dort wählen Antragstellende eine der freigegebenen Abteilungen.
  - **Am Handy ausfüllen** mit gezeichneter Unterschrift, Passbild und PDF-Anlagen (z. B. Attest, je höchstens 5 MB).
  - **Siegel:** Antrag, Beschluss und jeder Export werden versiegelt und lassen sich nachträglich nicht ändern. Eine öffentliche Prüfseite zeigt per QR-Code, ob ein Ausdruck unverändert ist.
  - **Beschluss** des Ausschusses einzeln oder gesammelt je Sitzung; die Anträge stehen in einer Übersicht nach Schritten (eingegangen, zurückgestellt, Übernahme offen, übernommen).
  - **Übernahme** legt Mitglied und Erziehungsberechtigte an (oder verknüpft vorhandene), speichert die Einwilligungen mit Wortlaut und Version, übernimmt Passbild und Anlagen und lädt auf Wunsch die Eltern ins Portal ein.
  - **Ausdruck** des Antrags als DIN-A4-PDF mit Siegel, Prüf-QR-Code und Beschlussvermerk.
- **DJF-Mitgliedsausweis drucken.** Im Mitglied unter ⋮ und direkt nach der Übernahme eines Antrags. Gedruckt werden nur die Angaben auf den vorgedruckten Ausweis (Positionen aus der offiziellen Druckvorlage), fett in Schreibmaschinenschrift, mit Passbild und Farbkorrektur für den gelben Karton. Live-Vorschau im Stil des Ausweises, Probedruck mit Hilfslinien und Druckerversatz je Browser.
- **Mitgliedschaft und DJF-Jahresmeldung.** Eintritte, Stufenwechsel, Abteilungswechsel und Austritte (mit Art und Grund nach DJF) werden je Abteilung mitgeschrieben und im Mitglied unter „Mitgliedschaft“ gezeigt. Die Jahresmeldung unter Mitglieder › Jahresmeldung berechnet genau die Felder des DJF-Statistikportals, prüft die Plausibilität wie das Portal, hat Kopier-Knöpfe und einen Excel-Export. Festgeschrieben wird sie versiegelt.
- **Dienst direkt als Übung im Ausbildungskalender anlegen.** Beim Anlegen eines Dienstes legt „Auch im Ausbildungskalender anlegen“ gleich einen veröffentlichten Termin an, in dem sich später Blöcke planen lassen. Nur mit dem Recht „Übungen und Pläne bearbeiten“ in der Abteilung; ein Thema ist dann Pflicht, der Dienst muss am selben Tag enden, Dienste für alle Abteilungen sind ausgenommen. Wie jeder veröffentlichte Termin wird er im Portal angekündigt. Bekannte Einschränkung: Zeit, Thema, Ort und Beschreibung eines verknüpften Dienstes werden beim Speichern im Ausbildungskalender überschrieben; im Dienstbuch sind diese Felder noch nicht gesperrt.
- **Wer hat was eingetragen.** Einträge, Qualifikationen und Sonderaufgaben zeigen „Angelegt von … am …“, Anhänge die hochladende Person und der Mitgliedschafts-Verlauf „eingetragen von …“. Bestehende Einträge bleiben ohne Angabe.
- **Zusatzfelder am Mitglied** für die ganze Organisation oder eine Abteilung (Text, Zahl, Datum, Auswahl, Ja/Nein), gepflegt unter Einstellungen › Mitglieder, sichtbar in Bearbeitung und Detailansicht.
- **Datenschutz (DSGVO):**
  - Impressum, Datenschutzerklärung und Nutzungsregeln des Portals als veröffentlichte, versionierte Seiten.
  - Einwilligungen mit Datum, Wortlaut und Version; Einwilligungsarten selbst festlegen; Eltern erteilen und widerrufen sie im Portal je Kind.
  - Geführter Austritt, Anonymisierung nach einstellbarer Frist und vollständiges Löschen ohne Reste in anderen Bereichen.
  - Datenauskunft je Person als ZIP (Art. 15/20 DSGVO).
  - Einstellbare Aufbewahrungsfristen mit nächtlichem Löschlauf; beendete Portal- und deaktivierte Konten werden nach Frist bereinigt.
  - Need-to-know: Kontaktdaten, vertrauliche Angaben und Gesundheitsangaben brauchen eigene Rechte; Gesundheitsangaben sind verschlüsselt und nur auf Abruf sichtbar.
  - `docs/privacy/` mit Übersicht, Verzeichnis-Vorlagen, TOM und Mustertexten.

### Geändert

- Mitgliedsstufen gehören zu einer Abteilung oder gelten zentral und lassen sich per Ziehen sortieren.
- Absage-Mails nennen nur Vorname und Initial, keinen Grund. Passwort-Rücksetzung läuft im Hintergrund, Mindestlänge 10 Zeichen.
- Der Export von Bestellungen verlangt eine frische Bestätigung und wird protokolliert.

### Behoben

- Native Dialoge erscheinen wieder mittig.
- Die Mitgliedsbearbeitung zeigt die Abteilungen des Mitglieds wieder an.

### Sicherheit

- Personenverzeichnis nur noch für gemeinsame Abteilungen; geheime Tokens erscheinen nicht mehr in Zugriffslogs; Massen-Import/-Export im Django-Admin entfernt.
- E-Mail-Adressen in Fehlerlogs maskiert.

## [3.3.1] – 2026-11-02

### Hinweise zum Update

**Vor dem Update bitte lesen.** Ein Update läuft immer mit dem `jfctl` der installierten Version. Bis einschließlich 3.3.0 enthält es den unten beschriebenen Fehler. Ohne diese Schritte kann auch das Update auf 3.3.1 „abgeschlossen“ melden, während die alte Version weiterläuft. Als root:

```bash
# 1. Welche Version läuft wirklich?
readlink /opt/jf-manager/current                      # z. B. releases/3.2.3
grep JF_VERSION /etc/jf-manager/jfctl.conf

# 2. Nur wenn beide Versionen abweichen: eingetragene Version auf die laufende setzen
sed -i 's/^JF_VERSION=.*/JF_VERSION=3.2.3/' /etc/jf-manager/jfctl.conf

# 3. Fehlenden Schlüssel eintragen (bisheriges Verhalten, bleibt stehen)
grep -q '^CSP_REPORT_ONLY=' /etc/jf-manager/app.env || echo 'CSP_REPORT_ONLY=false' >> /etc/jf-manager/app.env

# 4. Backup prüfen, aktualisieren, kontrollieren
jfctl backup list
jfctl update --version 3.3.1
readlink /opt/jf-manager/current                      # releases/3.3.1
jfctl doctor
```

- Die Reihenfolge einhalten und für diese Schritte nicht `jfctl config set` verwenden. `config set` schreibt die Version aus `jfctl.conf` in die Compose-Konfiguration; ein Neustart würde dann neue Images ohne Migration starten.
- Meldet `jfctl backup list` ein fehlendes Repository und gab es noch nie eine Sicherung, das Repository vorab von Hand anlegen. Der alte `jfctl` kann das noch nicht: `RESTIC_PASSWORD_FILE=/etc/jf-manager/backup.pass restic -r <JF_BACKUP_REPO aus jfctl.conf> init`.
- Ab 3.3.1 erkennt `jfctl` beide Probleme selbst. Spätere Updates brauchen diese Schritte nicht mehr.
- Keine Datenbankmigrationen.

### Behoben

- **`jfctl update` wechselt wieder wirklich auf die neue Version.** Seit 3.1.0 brach ein Update in Stufe 4 mit „unerwarteter Abbruch“ ab, wenn in `/etc/jf-manager/app.env` kein `CSP_REPORT_ONLY` stand. Das ist der Normalfall. Der Rückfall auf die alte Version lief dann nur in einem Teilprozess, und das Update machte danach weiter. Am Ende meldete jfctl „Update abgeschlossen“ und trug die neue Version ein, gestartet blieb aber die alte (#25). Ein fehlender Schlüssel gilt jetzt als „CSP durchsetzen“. Ein Rückfall läuft nur noch im eigentlichen Update-Prozess. Weicht die eingetragene Version von der laufenden ab, meldet `jfctl doctor` das, und `jfctl update` geht von der tatsächlich laufenden Version aus.
- **Fehlendes Backup-Repository blockiert Sicherung und Update nicht mehr.** `jfctl backup create` und `jfctl update` meldeten bei einem fehlenden Repository nur „nicht erreichbar oder Passwort falsch“ und legten es nie an. Jetzt unterscheiden sie: Repository fehlt, Passwort falsch, Ziel nicht erreichbar. Die Prüfung läuft vor dem Wartungsfenster. Hat die Installation noch nie eine Sicherung abgeschlossen, legt jfctl das Repository selbst an. Fehlt es nach erfolgreichen Sicherungen, bricht jfctl ab, statt still ein leeres Repository anzulegen. Neu: `jfctl backup init`. `jfctl doctor` prüft das Repository mit (#25).

## [3.3.0] – 2026-11-02

### Neu

- **Gemeinsame Dienste für alle Abteilungen.** Für Termine der ganzen Organisation, etwa eine Vollversammlung, gibt es beim Anlegen die Abteilung „Alle Abteilungen (gemeinsamer Dienst)“. Das können nur Konten mit organisationsweitem Zugriff wählen. Solche Dienste erscheinen in jeder Abteilung, gekennzeichnet mit „Alle Abteilungen“. Jede Abteilungsleitung erfasst dort die Anwesenheit ihrer eigenen Mitglieder. Bearbeiten und Löschen bleiben organisationsweiten Konten vorbehalten.
- **Abteilung in der Dienstliste.** In der Ansicht „Alle Abteilungen“ steht bei jedem Dienst, zu welcher Abteilung er gehört (am Desktop und mobil).

### Geändert

- **Kommende Dienste in der richtigen Reihenfolge.** Unter „Kommend“ steht der nächste Dienst immer oben, vergangene Dienste tauchen dort nicht mehr auf. Vorher konnte ein Ladevorgang im Hintergrund nach dem Anmelden oder beim Wechsel der Abteilung die Liste mit allen Diensten in absteigender Reihenfolge überschreiben.
- **„Anwesenheit offen“ als eigener Bereich.** Vergangene Dienste, bei denen noch Anwesenheiten fehlen, stehen am Desktop über den kommenden Diensten in einem eigenen Bereich (wie bisher schon in der mobilen Ansicht).
- **Neues Übungs-Handout zum Arbeiten während der Ausbildung.** PDF und Druckansicht zeigen auf der ersten Seite den Ablaufplan maßstäblich: Die Höhe eines Blocks entspricht seiner Dauer, Blöcke für mehrere oder alle Gruppen sind ein durchgehender Kasten, mit Ort und Ausbildern. Danach folgen „Wer ist wo?“ mit allen Einsätzen je Ausbilder und unbesetzten Stationen, Laufzettel je Gruppe und ein eigenes Blatt je Station zum Austeilen (Durchgänge zum Abhaken, Lernziel, Sicherheit, Material-Checkliste, Ablauf, Notizlinien). Zum Schluss kommen eine Packliste zum Abhaken und die Anmerkungen.
- **Handout im Branding der Organisation.** Das Handout übernimmt das gewählte Farbschema und das Logo der Organisation (ohne eigenes Logo das JF-Manager-Zeichen). Block-Inhalte behalten Überschriften, Listen und Hervorhebungen; Bilder werden auch als WebP oder SVG eingebettet. Am Bildschirm erscheint das Handout als weißes Blatt auf dem Seitenhintergrund.

### Behoben

- **Neue Dienste landen auch bei Admin-Konten in der richtigen Abteilung.** Ist oben eine Abteilung gewählt, wird der Dienst genau dort angelegt. Fehlt die Abteilung, etwa weil im Browser nach dem Update noch die alte Oberfläche lief, speichert das System bei organisationsweiten Konten keinen Dienst ohne Abteilung mehr. Stattdessen bittet es um die Auswahl, außer es gibt nur eine Abteilung. In der Ansicht „Alle Abteilungen“ fragt das Formular nach der Abteilung. Dienste, die durch den Fehler ohne Abteilung gespeichert wurden, erscheinen jetzt als gemeinsame Dienste und lassen sich im Formular einer Abteilung zuordnen (#25).

### Sicherheit

- `pyasn1` (indirekte Abhängigkeit, ASN.1-Verarbeitung) auf 0.6.5 aktualisiert, um vier bekannte Sicherheitslücken zu schließen.
- `follow-redirects` (indirekte Abhängigkeit der Oberfläche über axios) auf 1.16.2 aktualisiert: Bei Weiterleitungen konnten Zugangsdaten an ein anderes Ziel gelangen.

## [3.2.3] – 2026-10-30

### Behoben

- **Neue Dienste landen in der richtigen Abteilung.** Neu angelegte Dienste werden in der aktiven Abteilung gespeichert (vorher ohne Abteilung, dadurch 404 beim Öffnen). Das Anlegen ohne Abteilung wird für Nutzer mit mehreren Abteilungen abgelehnt, und die Zielabteilung beim Anlegen und Verschieben wird abteilungsgenau geprüft (#25).
- **Datumsfelder behalten den gewählten Tag.** Beim Speichern eines Datumsfelds (etwa Geburtstag, Qualifikation oder Dienst) wurde in Zeitzonen östlich von UTC, also auch in Deutschland, der Vortag gespeichert (aus 01.05. wurde 30.04.). Der ausgewählte Tag bleibt jetzt erhalten, und auch der Ablauf von Qualifikationen wird mit dem richtigen Kalendertag berechnet.

### Sicherheit

- Abhängigkeiten mit bekannten Sicherheitslücken aktualisiert: Pillow (Bildverarbeitung), Django REST Framework, certifi und DOMPurify. Dabei wurde die Fehlerauswertung der Slot-Konfiguration an die neue Fehlerform des Frameworks angepasst.
- Das Backend-Image enthält die aktuelle `tzdata` (Debian-Sicherheitsupdate DLA-4854-1).
- Die Pipeline-Workflows erhalten nur noch Lesezugriff auf das Repository, und die Weiterleitung per `hardNavigate` folgt ausschließlich Pfaden der eigenen Anwendung.

## [3.2.1] – 2026-10-12

### Geändert

- **Eine Dienstseite für alle Wege.** Ein Dienst öffnet sich jetzt immer gleich, egal ob aus dem Dienstbuch, aus der Ausbildungsplanung, aus der Handy-Ansicht oder vom Dashboard. Erster Reiter ist „Dienstdaten“ mit Termin, Ort, Leitung, Beschreibung und Nachbereitung; danach folgen Meldungen, Anwesenheit und Betreuende. Wer den Dienst nicht bearbeiten darf, sieht die Dienstdaten zum Lesen und zusätzlich den Reiter „Vorkommnisse“. Der Anwesenheits-Link in der Dienstliste öffnet weiterhin direkt „Anwesenheit“.
- **Übungen sichtbar löschen.** Abgesagte Übungen zeigen im Planer oben den Hinweis „Diese Übung ist abgesagt“ mit dem Knopf „Übung löschen“. Die Handy-Ansicht einer Übung hat jetzt ebenfalls „Löschen“. Im Planer-Menü „Weitere Aktionen“ steht „Löschen“ wie bisher.
- Der Link vom Planer zum Dienstbuch heißt jetzt „Dienst im Dienstbuch“.

## [3.2.0] – 2026-10-11

### Neu

- **Meldungen an Verwaltende.** Meldet sich jemand an, bewirbt sich (auch auf eine Position) oder meldet sich ab, erhalten alle Verwaltenden der Abteilung einschließlich Administration einen Eintrag im Eingang, eine E-Mail und eine Push-Mitteilung. Mehrere Meldungen zu einem Dienst werden in einer E-Mail zusammengefasst; wer die Meldung selbst erfasst hat, bekommt keine Mail.
- **Bewerbungen zuteilen.** Bewerbungen erzeugen im Eingang je Dienst eine Aufgabe „Bewerbungen zuteilen“. Sie wird automatisch erledigt, sobald die Zuteilung veröffentlicht ist oder keine Bewerbung mehr offen ist. Zugeteilte Personen werden wie bisher benachrichtigt.
- **Schnellerfassung.** In „Meldungen“ stehen alle Personen ohne Rückmeldung alphabetisch als Namensflächen. Ein Tipp erfasst die Anmeldung bzw. Bewerbung, zum Beispiel vom Papierzettel; optional mit Wunschposition. Von Betreuenden erfasste Meldungen sind gekennzeichnet.
- **Um Rückmeldung bitten.** Ein Knopf in „Meldungen“ fragt alle Personen ohne Rückmeldung per Portal, E-Mail und Push (höchstens einmal pro Stunde je Dienst). Personen ohne Portalkonto werden gezählt, damit sie persönlich gefragt werden können.
- **Neue Rückmeldungen auf einen Blick.** Kalender, Planer und Handy-Ansicht zeigen, wie viele neue Rückmeldungen seit dem letzten Öffnen der Meldungen eingegangen sind.
- **Übung löschen im Planer** über das Menü „Weitere Aktionen“, mit Hinweis, dass Teilnehmende dabei nicht benachrichtigt werden.

### Geändert

- Abmeldungen werden Verwaltenden jetzt immer per E-Mail und Push gemeldet, nicht nur kurz vor dem Dienst.
- Zum Löschen einer Übung genügt jetzt das Planungsrecht der Abteilung. Bisher fehlte den Planungsrollen das Löschrecht, sodass nur „Absagen“ möglich war.
- Neue Mitteilungsarten „Neue Anmeldungen und Bewerbungen“ und „Bitten um Rückmeldung“; alle Arten sind unter „Profil → Mitteilungen“ einzeln abschaltbar.

### Entfernt

- Veraltete OpenAPI-Datei `backend/schema.yml` aus dem Repository (die Anwendung liefert ihre Schnittstellenbeschreibung weiterhin selbst aus).

### Hinweise zum Update

- Enthält Datenbankmigrationen (`orders.0018`, `participation.0005`); sie laufen beim Update mit `jfctl` automatisch.
