# Urkunden und Serienbriefe

Du gestaltest eine Vorlage in Word oder PowerPoint und schreibst Platzhalter wie `{{ vorname }}` hinein. Der JF-Manager füllt sie für jedes gewählte Mitglied aus und liefert eine gemeinsame Datei. Jedes Mitglied beginnt darin auf einer neuen Seite oder Folie.

![Vorlage einer Urkunde und die fertigen Urkunden für zwei Mitglieder](../images/document-certificate.png)

*Eine Vorlage, zwei Ergebnisse. Ohne Profilbild bleibt die Stelle leer, alles andere behält seinen Platz.*

## Dokument erstellen

1. Öffne **Mitglieder** und setze Häkchen vor die gewünschten Mitglieder. Die Auswahl bleibt beim Suchen, Filtern und Blättern bestehen. Sollen alle Treffer hinein, brauchst du keine Häkchen.

    ![Mitgliederliste mit drei angekreuzten Mitgliedern](../images/document-select.png)

2. Wähle **Dokument erstellen** und die Vorlage. Darunter legst du fest, ob das Dokument für die ausgewählten Mitglieder oder für alle Treffer der Suche entsteht, höchstens 200 auf einmal.

    ![Dialog Dokument erstellen](../images/document-generate.png)

3. Hat die Vorlage [eigene Felder](#eigene-felder), führt **Weiter** zu einem zweiten Schritt. Dort trägst du sie ein.

4. **Word-Datei erstellen** oder **PowerPoint-Datei erstellen** lädt das Dokument herunter. Sieh es durch, bevor du druckst: Fehlt eine Angabe am Mitglied, bleibt die Stelle leer.

Ein PDF speicherst du in Word oder PowerPoint über **Speichern unter**. Auf dem Handy gibt es keine Häkchen; dort grenzt du die Mitglieder über Suche und Filter ein.

**Rechte:** Du brauchst **Mitglieder · Exportieren** und bestätigst den Abruf mit deinen Anmeldedaten. Er wird protokolliert. Nutzt eine Vorlage Angaben, die du nicht sehen darfst, entsteht kein Dokument und die Meldung nennt sie. Ausgeliehenes Material braucht zum Beispiel ein Leserecht im Inventar, das Jugendwarte nicht automatisch haben.

## Vorlage anlegen

Am schnellsten geht es mit einem Beispiel.

1. Öffne **Dokument erstellen → Vorlagen verwalten**.
2. Lade ein Beispiel herunter und passe es an. PowerPoint eignet sich gut für Urkunden, Word für Briefe. **Demo mit allen Möglichkeiten** zeigt jeden Platzhalter, alle Listen und Bedingungen in einer Word-Datei.
3. Wähle **Vorlage hochladen**, gib einen Namen an und lege unter **Gilt für** die Abteilung fest.

![Seite Dokumentvorlagen mit zwei Vorlagen und den Beispielen](../images/document-templates.png)

*Unter den Vorlagen stehen alle Platzhalter, auch eure Zusatzfelder. Ein Klick kopiert sie.*

Beim Hochladen prüft der JF-Manager die Datei. Kann er etwas nicht füllen, nennt er die Stelle und macht einen Vorschlag:

![Meldung zu einem falsch geschriebenen Platzhalter beim Hochladen](../images/document-upload-error.png)

Zum Ändern lädst du die Vorlage herunter, bearbeitest sie und ersetzt die Datei über das Stiftsymbol.

## Eigene Felder

Manches weiß der JF-Manager nicht, etwa das Jahr des Wettbewerbs oder die Platzierung. Damit du die Vorlage nicht jedes Mal ändern musst, denkst du dir einen Namen aus und schreibst ihn wie jeden anderen Platzhalter hinein: `{{ jahr }}` oder `{{ jahr_der_ehrung }}`. Erlaubt sind Buchstaben, Ziffern und `_`, keine Leerzeichen.

Nach dem Hochladen zeigt der JF-Manager, welche Felder er gefunden hat. Sieht eines nach einem Tippfehler aus, steht es dabei.

![Meldung nach dem Hochladen mit den gefundenen eigenen Feldern](../images/document-custom-fields.png)

Beim Erstellen füllst du die Felder aus. Für jedes Feld wählst du:

- **Für alle gleich:** Ein Eintrag gilt für alle Mitglieder, zum Beispiel das Jahr.
- **Je Mitglied:** Eine Tabelle zeigt eine Zeile je Mitglied. Hast du vorher schon etwas für alle eingetragen, steht es überall und du änderst nur die Ausnahmen.

![Eigene Felder ausfüllen: das Jahr für alle gleich, die Widmung je Mitglied](../images/document-entries.png)

**Werte aus Excel:** Kopiere dort die Zellen, klicke hier in das erste Feld und füge sie ein. Auch mehrere Spalten auf einmal gehen. Die Werte werden der Reihe nach verteilt, nicht nach Namen. Sortiere die Excel-Liste deshalb vorher wie die Tabelle.

Leere Felder sind erlaubt, die Stelle bleibt dann frei. Die Einträge gelten nur für dieses eine Dokument und werden nicht gespeichert.

## Profilbild einsetzen

![In drei Schritten zum Profilbild: Bild einfügen, Alternativtext eintragen, fertiges Dokument](../images/document-photo.png)

1. Füge in Word oder PowerPoint irgendein Bild ein. Seine Größe, Position und sein Rahmen gelten später für das Profilbild.
2. Klicke mit der rechten Maustaste auf das Bild, öffne den **Alternativtext** und trage nur `{{ foto }}` ein.

Das Profilbild wird passend zugeschnitten. Hat ein Mitglied keines, bleibt die Stelle leer. Einen eigenen Text für diesen Fall schreibst du mit `{% if foto %}{% else %}Bitte Foto abgeben{% endif %}`.

## Tabellen und Bedingungen

![Briefvorlage mit Tabelle und der fertige Brief](../images/document-letter.png)

*Die Zeilen mit `{%tr … %}` und die Absätze mit `{%p … %}` verschwinden im fertigen Brief.*

| Ziel | So schreibst du es |
| --- | --- |
| Angabe einsetzen | `{{ vorname }}`, eigenes Zusatzfeld: `{{ zusatz.schule }}` |
| Eigenes Feld | `{{ jahr }}`, nur wenn ausgefüllt: `{% if platz %}{{ platz }}. Platz{% endif %}` |
| Text nur manchmal | `{% if geschlecht == "Weiblich" %}Liebe{% else %}Lieber{% endif %}` |
| Ganzer Absatz nur manchmal | ein Absatz mit `{%p if ausgetreten %}`, darunter der Text, darunter ein Absatz mit `{%p endif %}` |
| Aufzählung im Satz | `{% for q in qualifikationen %}{{ q.name }} {% endfor %}` |
| Tabelle | eine Zeile mit `{%tr for m in material %}`, darunter die Zeile mit den Angaben, darunter eine Zeile mit `{%tr endfor %}` |

Als Liste oder Tabelle gibt es Eltern, ausgeliehenes Material, Qualifikationen und Sonderaufgaben. Klappe die Liste auf der Seite **Dokumentvorlagen** auf, dort steht die fertige Schreibweise:

![Platzhalter für die Tabelle Ausgeliehenes Material](../images/document-placeholders.png)

## Gut zu wissen

- **Word:** Platzhalter funktionieren auch in Kopf- und Fußzeilen. Seitenzahlen beginnen je Mitglied bei 1. Für „Seite 1 von 2“ nimmst du das Feld `SectionPages` statt `NumPages`. Fuß- und Endnoten sind nicht möglich.
- **PowerPoint:** Die ganze Vorlage wird je Mitglied wiederholt, auch bei mehreren Folien. Platzhalter gehören direkt auf die Folie, nicht in den Folienmaster. Diagramme und SmartArt fügst du als Bild ein, Links auf andere Folien sind nicht möglich. Notizen werden nicht übernommen.
- Dateien mit Makros werden abgelehnt.
- `{{ geburtsdatum }}` setzt das Recht **Geburtsdatum** voraus. Ohne dieses Recht nimmst du `{{ alter }}`.
- Gesundheitsangaben gibt es bewusst nicht als Platzhalter.
