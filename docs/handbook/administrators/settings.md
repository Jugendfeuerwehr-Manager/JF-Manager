# Einstellungen und Stammdaten

Die Einstellungen sind nach Themen geordnet: **Zugang**, **Organisation**, **Arbeitsbereiche**, **Kommunikation** und **System**. Du siehst nur Themen, für die du Rechte hast. Am Computer ersetzt ihre Liste die Modulnavigation, **Alle Bereiche** führt zurück; am Handy beginnst du auf der Übersicht. Die Suche dort findet auch einzelne Felder, etwa „Logo“ oder „Erinnerung“.

Sobald du etwas änderst, erscheint unten eine Leiste mit **Speichern** und **Verwerfen**. Verlässt du die Seite vorher, fragt die Anwendung nach. Eine geänderte Standardeinstellung bearbeitet normalerweise keine vorhandenen Datensätze rückwirkend.

| Seite | Was du dort einrichtest | Wirkung / worauf achten? |
| --- | --- | --- |
| Personen, Rollen, Abteilungen | Konten, Rechte und Teams | Siehe [Rollen und Berechtigungen](roles.md) |
| Einrichtung → Schritt für Schritt | Geführter Überblick mit Links zu vorhandenen Webverwaltungen | Zeigt den echten Stand; Öffnen verändert nichts |
| Auftritt → Name & Farbe | Anwendungsname, Organisationsbezeichnung, Logo, Farbe | Logo ist öffentlich; keine privaten Dokumente hochladen |
| Auftritt → Bezeichnungen | Modulnamen für Mitglieder, Dienstbuch und Ausbildungsplanung sowie der Begriff für Betreuende (z. B. Trainer oder Ausbilder) | Ändert Navigationstexte, Überschriften und Berichte, keine Daten oder Rechte |
| Auftritt → Anmeldeseite | Überschrift, Einleitung, Kopf-/Fußzeile und Formularhinweis | Öffentlich sichtbarer reiner Text; leere Felder ausblenden |
| Module | Jahresmeldung für die ganze Organisation ein- oder ausschalten | Aus: Menüpunkt, Folien für den Jahresbericht und Angaben zur Statistik an Mitgliedern und Diensten verschwinden; vorhandene Daten bleiben und sind nach dem Einschalten wieder da |
| Mitglieder | Gruppen (eine oder mehrere pro Mitglied), Mitgliedstatus (Stufen und ihre Kategorie für die Jahresmeldung), Zusatzfelder, Eintragstypen | Kategorie einer Stufe bestimmt die Jahresmeldung; benutzte Zusatzfelder lassen sich nur deaktivieren; „Nur eine Gruppe“ lässt sich erst speichern, wenn niemand mehr in mehreren Gruppen ist |
| Dienste & Übungen → Dienste | Standardzeiten, Rückmeldung der Betreuenden, Erinnerungen, Personenkreise, Titel in Push, Kalender-Abo | Beginn muss vor Ende liegen; Rückmeldung, Erinnerungen und Kalender-Abo sind zunächst aus |
| Dienste & Übungen → Übungsstandards | Standardbeginn/-ende und Bausteindauer | Gilt für neue Übungen/Bausteine; Dauer 1–480 Minuten |
| Bestellungen | Bestellkonfiguration und Fachverwaltungen | Zulässige Statusübergänge und Benachrichtigungen gemeinsam prüfen |
| E-Mail & Push → E-Mail / E-Mail-Vorlagen | SMTP und Nachrichtenlayouts/-texte | Speichern vor Verbindungstest; Testversand ausdrücklich bestätigen |
| Anmeldung & Sicherheit → LDAP / Single Sign-On | Verzeichnis, externe Anmeldung und Rollenmapping | Neue Anmeldung mit Testkonto prüfen; lokalen Notfallzugang erhalten |
| Anmeldung & Sicherheit → Sitzungen | Abmeldung bei Untätigkeit, Höchstdauer, Wiederholung des zweiten Faktors (1–30 Tage), Dauer einer Bestätigung (1–15 Minuten) | Kürzere Zeiten gelten sofort für laufende Sitzungen; gesperrte Felder legt der Betrieb auf dem Server fest |
| Anmeldung & Sicherheit → Sitzungen | Inaktivität und maximale Dauer, normale/privilegierte Konten | Wirkt bei nächster Sitzungsprüfung; Maximum mindestens Inaktivität |
| E-Mail & Push → Push | Kontaktadresse, Versandschlüssel, Aktivierung | Geräte müssen zusätzlich im eigenen Profil zustimmen |
| Datenschutz | Impressum, Datenschutzerklärung, Einwilligungsarten, Aufbewahrungsfristen und Verschlüsselung interner Einträge | Veröffentlichte Versionen sind öffentlich und bleiben als Nachweis erhalten; Umschalten der Verschlüsselung stellt vorhandene Einträge im Hintergrund um |
| Einrichtung → Alle Felder | Speicherung, Herkunft, Regeln und Wirksamkeit | Hostvorgaben sind gesperrt; keine Geheimniswerte angezeigt |
| Betrieb | Version, Sicherung und Workerzustand | Nur lesen; Hoständerungen über `jfctl` |

## Fachstammdaten

Der Einrichtungsassistent verlinkt Gruppen, Anwesenheitsstatus, Ereignisarten, Qualifikations- und Aufgabentypen, Übungsvorlagen, Inventar und Bestellartikel/-abläufe. Diese Bereiche benötigen die jeweilige Fachrolle. Prüfe vor Änderungen, ob vorhandene Daten oder zugewiesene Rollen betroffen sind.

### Rückmeldung, Erinnerungen und Personenkreise

Unter **Dienste & Übungen → Dienste** legst du fest, wie Dienste nach Zu- oder Absagen fragen. Die Werte gelten für die Organisation; jede Abteilung kann **Eigene Werte für diese Abteilung** einschalten. Einzelne Dienste dürfen davon abweichen.

![Karte „Teilnahme und Erinnerungen“ mit Frist, Zeitpunkten und Nachtruhe](../images/settings-duties.png)

- **Betreuende um Zu- oder Absage bitten:** Beim Einschalten werden auch bereits veröffentlichte Dienste zur Rückmeldung angeboten.
- **Absagen brauchen einen Grund:** gilt, wenn Betreuende selbst absagen. Tragen Planende eine Absage ein, bleibt der Grund freiwillig.
- **Erinnerungen:** bis zu sechs Zeitpunkte je Reihe, höchstens 14 Tage vorher. „Ohne Rückmeldung“ zählt bis zur Rückmeldefrist, „Zugesagt“ bis zum Beginn. Täglich erinnerst du mit den Zeitpunkten 3, 2 und 1 Tag.
- **Nachtruhe:** Fällt eine Erinnerung hinein, kommt sie am Abend davor.
- **Personenkreise:** Der Standardkreis umfasst alle, die in der Abteilung Anwesenheiten erfassen dürfen. Weitere Kreise wie „Führung“ stellst du aus Rollen und einzelnen Personen zusammen. Ein Kreis gibt niemandem Rechte.

Werte einer Abteilung ändert, wer dort Übungen planen darf. Den Standard der Organisation ändern nur Konten, die das für alle Abteilungen dürfen.

**Kalender-Abo erlauben** schaltet persönliche Kalenderadressen frei. Wer eine solche Adresse kennt, sieht die Diensttermine dieser Person ohne Anmeldung. Derselbe Schalter gilt für den [Kalender-Link einer Abteilung](../operators/training.md#kalender-link-fur-monitor-und-alarmierungssoftware), den Abteilungsjugendwarte für andere Systeme wie einen Monitor anlegen. Kläre vorher mit den Datenschutzverantwortlichen, ob ihr das zulasst. Ausschalten sperrt alle Adressen sofort. Steht vor dem JF-Manager ein eigener Reverse Proxy, muss er den Pfad `/api/v1/calendar/` in seinen Protokollen maskieren.

### Handykarten

Unter **Mitglieder → Handykarten** legst du fest, welche ein oder zwei Angaben in der Mitgliederliste am Telefon unter dem Namen stehen, für alle oder je Abteilung. Dieselbe Einstellung erreichen Abteilungsjugendwarte ohne Zugang zu den Einstellungen in der Mitgliederliste, siehe [Mitglieder](../operators/members.md#mitgliedertabelle-anpassen).

### Gruppen: eine oder mehrere pro Mitglied

Unter **Mitglieder → Gruppen** legst du fest, ob ein Mitglied mehreren Gruppen angehören darf, etwa „Dienstbetrieb“ und „Leistungsspange“.

![Karte „Gruppen“ mit Organisationsstandard und Einstellung je Abteilung](../images/settings-groups.png)

- **Standard der Organisation:** gilt für jede Abteilung ohne eigene Einstellung und für zentrale Gruppen. Ohne Einstellung gilt „nur eine Gruppe“, wie vor dieser Funktion.
- **Pro Abteilung:** „Wie Organisation“, „Nur eine Gruppe“ oder „Mehrere Gruppen erlaubt“. Das Abzeichen rechts zeigt, was gerade gilt.
- **Zurückstellen auf „Nur eine Gruppe“** gelingt erst, wenn kein Mitglied der betroffenen Abteilungen mehr in mehreren Gruppen ist. Beim Speichern nennt ein Hinweis die betroffenen Mitglieder mit ihren Gruppen; ordne sie in der Gruppenübersicht einer Gruppe zu und speichere dann erneut. Es wird nichts automatisch entfernt. Wer die Mitglieder einer Abteilung nicht sehen darf, sieht nur ihre Anzahl.
- **Wer darf das?** Eine Abteilung ändert, wer dort „Gruppen bearbeiten“ hat (etwa Jugendwart oder Abteilungsjugendwart). Den Standard der Organisation ändert nur die organisationsweite Verwaltung mit demselben Recht. Andere sehen die Einstellung nur lesend.

![Hinweis beim Umstellen: betroffene Mitglieder mit ihren Gruppen](../images/settings-groups-conflict.png)

*Zurück auf „Nur eine Gruppe“ geht erst, wenn niemand mehr in mehreren Gruppen ist.*

Ausbildungsdienste erreichen jedes Mitglied, das in mindestens einer gewählten Gruppe ist, und laden es trotzdem nur einmal ein.

### Eintragstypen für Eltern

Unter **Mitglieder → Eintragstypen** legt der Schalter **Für Eltern** fest, dass neue Einträge dieses Typs voreingestellt im Elternportal sichtbar sind. Die Voreinstellung lässt sich pro Eintrag ändern. Den Schalter bedienen nur Personen mit dem Recht Elternrückmeldungen. Die Demodaten bringen den Typ „Rückmeldung Eltern“ mit; in bestehenden Installationen legst du ihn einmal je Abteilung an.

### Einträge verschlüsseln

**Datenschutz → Aufbewahrung und Verschlüsselung → Texte interner Einträge verschlüsseln** ist standardmäßig an. Texte von Einträgen für Eltern sind immer verschlüsselt. Ausgeschaltet liegen interne Einträge im Klartext in der Datenbank und sind in der Suche wieder auffindbar. Nach dem Umschalten stellt der Worker vorhandene Einträge um; das dauert je nach Bestand einige Sekunden bis Minuten.

## Herkunft und Geheimnisse

Einstellungen können aus Datenbank oder Hostvorgaben stammen. Prüfe **Einrichtung → Alle Felder**, wenn ein Wert gesperrt ist oder eine Änderung keine erwartete Wirkung zeigt. Ein unverändertes leeres Geheimnisfeld erhält den gespeicherten Wert; eine ausdrücklich angebotene Entfernung ist eine andere Aktion. Gespeicherte Geheimnisse werden nicht zurückgegeben.

## Push einrichten

1. Unter **E-Mail & Push → Push** eine gültige Kontaktadresse (`mailto:` oder `https://`) eintragen.
2. **Versandschlüssel sicher erzeugen** wählen, sofern keine vorhanden sind.
3. Push ausdrücklich aktivieren. Im Profil eines Testgeräts Mitteilungen erlauben und Test senden.
4. Zustellung und die Auswahl der Kategorien prüfen.

Schlüsselwechsel schaltet Push aus und erfordert eine erneute Anmeldung aller Geräte. Verändere ein bestehendes Paar nur mit einem abgestimmten Wechselplan. Geplante Teilnahme-Mitteilungen sind noch nicht Teil dieses Handbuchstands.

## Impressum und Datenschutzerklärung

Unter **Datenschutz** pflegst du beide Texte im Editor. **Entwurf speichern** ändert nichts Öffentliches. **Veröffentlichen** friert den Entwurf als neue Version ein. Sie erscheint dann unter `/impressum` bzw. `/datenschutz`, verlinkt auf der Anmeldeseite, im Portal und im Benutzermenü. Ältere Versionen bleiben erhalten und lassen sich nicht ändern.

Nimmt ein Elternteil eine Portal-Einladung an, speichert die Anwendung die Kenntnisnahme mit der dann gültigen Version (z. B. `privacy:v3`). Freiwillige Foto-Einwilligungen aus der Einladung landen beim Kind. Weitere Einwilligungen, etwa nach einem Papierformular, erfasst die Leitung beim Mitglied, beim Elternteil oder am Konto. Ein Widerruf ist ein neuer Eintrag; der Verlauf bleibt vollständig.

Als dritten Text pflegt ihr hier die **Nutzungsregeln Portal** (öffentlich unter `/nutzungsregeln`). Wer bei aktivem Portal die Mitgliedschaft beantragt, bestätigt sie; das wird als Einwilligungsart „Nutzungsregeln des Portals akzeptiert“ mit der gültigen Version gespeichert.

Unter **Einwilligungsarten** legt ihr fest, welche Einwilligungen es gibt, und ergänzt eigene (z. B. „Teilnahme an Ausfahrten“). Für jede Art gibt es einen Wortlaut. Ändert ihr ihn, steigt die Version; bestehende Einwilligungen behalten die Version, für die sie erteilt wurden. Ist **Im Portal anbieten** eingeschaltet, erteilen und widerrufen Eltern die Einwilligung im Portal unter **Einwilligungen** selbst für jedes Kind. Jede Änderung wird mit Datum, Person und Wortlaut protokolliert. Die Jugendwarte der Abteilung des Kindes (Recht „Mitglieder anonymisieren“) bekommen einen Eintrag im Eingang und je nach Einstellung eine E-Mail oder Push-Mitteilung. Mitgelieferte und bereits verwendete Arten lassen sich nicht löschen, nur deaktivieren; ein Widerruf bleibt auch für deaktivierte Arten möglich.

Rechte: `settings_manager.view_privacy_settings` bzw. `change_privacy_settings` (oder die entsprechenden Rechte für alle Einstellungen). Die Texte sind keine Rechtsberatung; lass sie von der oder dem Datenschutzbeauftragten des Trägers prüfen. Vorlagen und Checkliste: [Datenschutz](../../privacy/README.md).

## Betriebsstatus

Unter **Einstellungen → Betrieb** stehen Version, letzte Sicherung und Hintergrundaufgaben. Bei fehlgeschlagener oder veralteter Sicherung, alten Statusangaben oder angehaltenen Workern das Serverteam informieren. Die Seite ist eine Momentaufnahme der von `jfctl` geschriebenen Datei und bietet keine Hoststeuerung.

Weitere Feldregeln und Beispiele: [Einrichtung und Konfiguration](../../domains/configuration.md).
