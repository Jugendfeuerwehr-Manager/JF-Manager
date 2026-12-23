# Dokumentvorlagen (Urkunden und Serienbriefe)

App `documents`, Issue #71. Nutzung: [Handbuch](../handbook/operators/members.md#urkunden-und-serienbriefe-erstellen).

## Ablauf

1. `services/checking.py` prüft eine DOCX beim Hochladen und vor jedem Erstellen: Dateiformat, keine DTD, keine Fuß- oder Endnoten, nur bekannte Platzhalter. Erlaubt ist ein kleiner Teil von Jinja (Felder, `for` über bekannte Listen bis Tiefe 2, `if`, Filter `upper`, `lower`, `length`); Aufrufe, Rechnen und Zuweisungen werden abgelehnt.
2. `services/context.py` liest die Werte. Es gelten `members.field_access` für Felder und je Liste ein eigenes Recht (`services/placeholders.py`). Fehlt eines, wird das Dokument verweigert statt lückenhaft ausgegeben. Gesundheitsangaben stehen nicht zur Verfügung.
3. `services/engine.py` füllt mit `docxtpl` in einer Jinja-Sandbox mit Escaping.
4. `services/merging.py` fügt die Exemplare zusammen. Jedes behält Seitenformat, Kopf- und Fußzeile; Seitenzahlen und Nummerierungen beginnen neu.

Höchstens 200 Mitglieder je Dokument, weil im Request gerendert wird (200 Exemplare dauerten auf einem Entwicklungsrechner 2 bis 4 Sekunden).

## API

| Endpunkt | Zweck | Recht |
| --- | --- | --- |
| `GET/POST /api/v1/document-templates/`, `PATCH/DELETE …/{id}/` | Vorlagen verwalten (Upload als Multipart, Feld `file`) | `documents.*_documenttemplate` in der besitzenden Abteilung; Vorlagen der Organisation sind lesbar, Schreiben nur organisationsweit |
| `GET …/{id}/download/` | Vorlagendatei | `view` |
| `GET …/placeholders/`, `GET …/sample/?kind=letter\|certificate` | Platzhalter, Beispielvorlagen | `view` |
| `POST …/{id}/generate/` mit `{"member_ids": […]}` | gefüllte DOCX | `view` sowie `members.view_member` und `members.export_member` für jedes Mitglied, Step-up, Eintrag in `ExportAudit` |

Neuer Platzhalter: Eintrag in `services/placeholders.py` und Wert in `services/context.py`; Oberfläche und Prüfung folgen daraus.
