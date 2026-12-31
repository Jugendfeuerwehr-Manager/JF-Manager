# Dokumentvorlagen (Urkunden und Serienbriefe)

App `documents`, Issue #71. Nutzung: [Handbuch](../handbook/operators/documents.md).

## Ablauf

1. `services/checking.py` prüft eine DOCX oder PPTX beim Hochladen und vor jedem Erstellen: Dateiformat, keine DTD, keine Fuß- oder Endnoten, keine Diagramme oder SmartArt auf Folien, nur bekannte Platzhalter und eigene Felder. Erlaubt ist ein kleiner Teil von Jinja (Felder, `for` über bekannte Listen bis Tiefe 2, `if`, Filter `upper`, `lower`, `length`); Aufrufe, Rechnen und Zuweisungen werden abgelehnt.
2. `services/context.py` liest die Werte. Es gelten `members.field_access` für Felder und je Liste ein eigenes Recht (`services/placeholders.py`). Fehlt eines, wird das Dokument verweigert statt lückenhaft ausgegeben. Gesundheitsangaben stehen nicht zur Verfügung.
3. `services/engine.py` füllt Word-Dateien mit `docxtpl` in einer Jinja-Sandbox mit Escaping.
4. `services/powerpoint.py` füllt Folien mit derselben Sandbox und denselben Tags (`{%p`, `{%tr`) und legt je Mitglied eine Kopie aller Folien an. Bilder und Links werden übernommen, Notizen, Kommentare und Abschnitte nicht.
5. `services/merging.py` fügt die Word-Exemplare zusammen. Jedes behält Seitenformat, Kopf- und Fußzeile; Seitenzahlen und Nummerierungen beginnen neu.

**Eigene Felder:** Ein einfacher Name, den der Katalog nicht kennt, ist ein Feld, das beim Erstellen ausgefüllt wird. Unbekannte Listen, Zusatzfelder und Namen mit Punkt bleiben Fehler, ebenso bekannte Namen in anderer Schreibweise (`Vorname`, `straße`). Beim Hochladen landen die Namen in `DocumentTemplate.custom_fields`, mit dem ähnlichsten bekannten Platzhalter als Hinweis auf Tippfehler. Beim Erstellen zählt wieder die Datei selbst: Fehlt eine Angabe im Request, wird das Dokument verweigert, ein leerer Text ist erlaubt. Angaben zu bekannten Platzhaltern werden ignoriert, Mitgliederdaten lassen sich so nicht überschreiben. Gespeichert werden die Angaben nicht. Kommt später ein Platzhalter gleichen Namens in den Katalog, gilt dieser.

**Foto:** `{{ foto }}` steht im Alternativtext (`descr`) eines Bildes. Beim Füllen wird dort nur die Nummer des Mitglieds vermerkt; `services/photos.py` ersetzt die Bilder zum Schluss, zugeschnitten auf das Seitenverhältnis des Vorlagenbildes. Ohne Profilbild oder bei fehlender Datei kommt ein unsichtbares Bild an die Stelle. Wie in der Mitgliederliste genügt das Leserecht für das Mitglied.

Höchstens 200 Mitglieder je Dokument, weil im Request und nicht im Worker gerendert wird: So müssen fertige Dateien mit Personendaten nicht zwischengespeichert werden. Das kostet wenig (200 Exemplare dauerten auf einem Entwicklungsrechner 2 bis 4 Sekunden).

## API

| Endpunkt | Zweck | Recht |
| --- | --- | --- |
| `GET/POST /api/v1/document-templates/`, `PATCH/DELETE …/{id}/` | Vorlagen verwalten (Upload als Multipart, Feld `file`) | `documents.*_documenttemplate` in der besitzenden Abteilung; Vorlagen der Organisation sind lesbar, Schreiben nur organisationsweit |
| `GET …/{id}/download/` | Vorlagendatei | `view` |
| `GET …/placeholders/`, `GET …/sample/?kind=letter\|certificate\|slides\|demo` | Platzhalter, Beispielvorlagen | `view` |
| `POST …/{id}/generate/` mit `{"member_ids": […], "shared_values": {"jahr": "2026"}, "member_values": {"12": {"platz": "1"}}}`; die beiden letzten nur für eigene Felder, je Mitglied hat Vorrang | gefüllte Datei im Format der Vorlage | `view` sowie `members.view_member` und `members.export_member` für jedes Mitglied, Step-up, Eintrag in `ExportAudit` |

Neuer Platzhalter: Eintrag in `services/placeholders.py` und Wert in `services/context.py`; Oberfläche und Prüfung folgen daraus.
