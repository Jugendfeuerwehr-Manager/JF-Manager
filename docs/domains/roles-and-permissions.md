# Rollen und Berechtigungen

Stand: 06.10.2026. Die [Rollenübersicht](../planning/role-permission-manifest.md) erklärt alle 16 ausgelieferten Vorlagen. Rollen addieren sich innerhalb des zugewiesenen Bereichs. Systemadministration verwaltet Konten, Integrationen und Konfiguration; fachlichen Zugriff erhält sie durch zusätzliche Rollen. Staff allein ist kein Fachrecht.

## Personen, Rollen und Abteilungen

Zugang und Rechte liegen in den **Einstellungen** unter **Zugang**. Frühere Adressen (`/users`, `/roles`, `/role-templates`, `/departments`) leiten dorthin weiter.

- **Personen**: alle Konten, je Person ihre Rollen, was sie damit darf, und das Konto selbst.
- **Rollen**: was Betreuer, Jugendleiter und andere dürfen. Hier passt du Rollen an und legst neue an.
- **Abteilungen**: die Abteilungen und ihre Teams.

Am Handy öffnet ein Eintrag eine eigene Seite, am Computer steht er neben der Liste. Wer keine Konten verwaltet, sieht unter **Personen** nur, was er vergeben darf: Leitungen mit Vergaberecht die Personen, alle anderen ihre eigenen Rechte. Administrierende und delegierende Leitungen brauchen einen zweiten Faktor; ist die Bestätigung abgelaufen, fragt die Anwendung vor einer geschützten Aktion erneut.

Die Liste der Personen lässt sich durchsuchen und filtern: **Ohne Rolle**, je Abteilung, **Ohne Zwei-Faktor**, **Portal** und **Gesperrt**. Portalzugänge von Eltern und Mitgliedern brauchen keine Rolle.

## Einer Person Rollen geben

1. Unter **Personen** die Person öffnen. Das eigene Konto lässt sich nur ansehen. Bei gesperrten Konten erscheinen Rollen und Rechte wieder, sobald sie aktiv sind.
2. Unter **Rollen** steht jeder Ort mit den Rollen, die dort gelten: **Ganze Organisation** oder eine Abteilung. **Ändern** öffnet die Auswahl für diesen Ort, **Rolle an anderem Ort** einen weiteren.
3. Rollen ein- oder ausschalten. Darunter steht, welche Rechte dazukommen oder wegfallen; besonders geschützte Daten sind mit einem Schloss markiert.
4. **Übernehmen** speichert. Hat sich zwischenzeitlich etwas geändert, bleibt die Auswahl offen und nennt den Grund.

Rollen aus LDAP oder Single Sign-On tragen ein Schloss. Sie lassen sich hier nicht entfernen, sondern nur über die zugehörige Zuordnung oder den Anbieter. Leitungen sehen und vergeben nur Rollen, die für ihre Abteilungen freigegeben sind.

Aus Sicht einer Abteilung geht es auch: Unter **Abteilungen** zeigt jede Abteilung ihr Team. Dort nimmst du Personen auf, gibst ihnen Rollen und entfernst sie wieder.

## Ausnahmen für eine Person

Reicht keine Rolle aus, gibst du einzelne Rechte unter **Ausnahmen** (früher „Einzelrechte“). Sie gelten **nur in einer Abteilung** oder **in jeder eigenen Abteilung**.

1. **Ausnahmen bearbeiten** öffnen und wählen, wo sie gelten.
2. Rechte wie bei einer Rolle setzen. Was ein Recht voraussetzt, wird mitgesetzt.
3. **Speichern**.

Ausnahmen vergibt nur, wer Rollen administrativ zuweist. Wer kein Superuser ist, kann nur Rechte weitergeben, die er selbst hat, und keine Verwaltungsrechte (Konten, Rollen, Einstellungen). Änderungen an Rollen lassen Ausnahmen unberührt.

## Was darf diese Person?

**Was darf …?** fasst Rollen und Ausnahmen je Ort zusammen: ansehen (Auge), anlegen und ändern (Stift), löschen (Papierkorb), dazu Sonderrechte wie Exportieren. Unter **Nachschlagen** findest du ein einzelnes Recht und die Rolle, aus der es stammt. Bei Superusern steht ein Hinweis, dass sie unabhängig von Rollen alles dürfen.

## Rollen anpassen und anlegen

Unter **Rollen** stehen die Rollen je Abteilung, für die ganze Organisation und archivierte Rollen. Eine Rolle zeigt, wer sie hat und was sie erlaubt.

- **Neue Rolle**: Name, Beschreibung und Geltung (**Je Abteilung** oder **Überall**) eintragen, Rechte setzen, speichern. Die Geltung ist danach fest.
- **Mehr → Kopieren** legt eine eigenständige Kopie mit denselben Rechten an, ohne Zuweisungen und ohne Freigabe.
- **Auf Standard zurücksetzen** übernimmt bei mitgelieferten Rollen die Rechte der aktuellen Version in den Entwurf. Gespeichert wird erst mit **Speichern**.
- **Mehr → Archivieren** verhindert neue Zuweisungen; bestehende bleiben wirksam.

Die Rechte stehen nach Bereichen (Mitglieder, Dienste und Ausbildung, Material, …). Für jedes Thema wählst du eine Stufe:

| Stufe | Bedeutung |
| --- | --- |
| Nichts | kein Zugriff |
| Ansehen | lesen |
| Bearbeiten | lesen, anlegen und ändern |
| Alles | zusätzlich löschen |

Sonderrechte wie **Exportieren** oder **Gesundheit** schaltest du darunter einzeln dazu; ein Schloss kennzeichnet besonders geschützte Daten. **Was heißt das genau?** zeigt jedes einzelne Recht mit Erklärung. Passt eine Kombination zu keiner Stufe, bleibt sie erhalten und wird als **Eigene Auswahl** angezeigt.

Vor dem Speichern nennt die Leiste unten alle Änderungen und wie viele Personen betroffen sind. Geänderte Rechte wirken nach dem Speichern sofort für alle mit dieser Rolle.

## Delegation freigeben

Bei Rollen je Abteilung bedeutet **Abteilungsleitungen dürfen sie vergeben**: Berechtigte Leitungen können die Rolle an andere Personen ihrer Abteilung vergeben, ohne deren Rechte zu verändern. Der Schalter allein erteilt noch keine Freigabe; dazu dient **Jetzt freigeben** darunter. Die Freigabe gilt für genau die aktuellen Rechte; jede Rechteänderung macht sie unwirksam. Organisations-, administrative und anonymisierende beziehungsweise löschende Rollen werden nicht als untergeordnete Fachrolle freigegeben.

Der Jugendwart kann Abteilungsjugendwarte und freigegebene untergeordnete Rollen zuweisen. Der Abteilungsjugendwart kann freigegebene Fachrollen seiner Abteilung zuweisen. Organisationsrollen einschließlich Jugendwart und Systemadministration vergibt ausschließlich die Systemadministration. Jugendleiter und Betreuer besitzen selbst kein Delegationsrecht.

## Entfernen und Herkunft verstehen

Die Erklärung kennzeichnet **Lokal**, **LDAP** und **OIDC**. Eine lokale Rolle wird bei der Person über **Ändern** ausgeschaltet. Besteht dieselbe Rolle zusätzlich aus einer externen Quelle, zeigt die Vorschau, dass diese wirksam bleibt. Eine externe Rolle wird über das zugehörige Mapping beziehungsweise den Anbieter entzogen; lokales Entfernen überschreibt sie nicht. LDAP- und OIDC-Quellen sind voneinander unabhängig. Mappinglöschung entzieht ihre eigenen Quellen unmittelbar. Bei fehlender Gruppenzugehörigkeit wirkt die konfigurierte Entzugsregel beim nächsten erfolgreichen Login.

Archivieren verhindert neue Zuweisungen und erhält bestehende Rechte. Für einen Entzug deshalb die einzelnen Zuweisungen beziehungsweise externen Mappings bearbeiten. Vorlagen duplizieren erzeugt eine eigenständige, noch nicht freigegebene Rolle. Rechteänderungen einer bereits zugewiesenen Gruppe wirken unmittelbar auf deren Personen; vorher den Soll/Ist-Vergleich und die Zuweisungszahlen prüfen.

## Mitgliederdaten nach Erforderlichkeit (DSGVO)

Das Leserecht auf Mitglieder (`members.view_member`) zeigt nur Name, Gruppe, Status, Alter, Ein- und Austritt. Weitere Felder brauchen eigene Rechte in einer Abteilung des Mitglieds:

| Recht | Felder | Standardrollen |
| --- | --- | --- |
| `members.view_member_birthday` | Geburtsdatum (sonst nur das Alter in Jahren) | Jugendwart, Abteilungsjugendwart, Jugendleiter |
| `members.view_member_contact` | E-Mail, Adresse, Telefon, Mobil | Jugendwart, Abteilungsjugendwart, Jugendleiter |
| `members.view_member_sensitive` | Bemerkungen, Ausweisnummer, Schwimmfähigkeit | Jugendwart, Abteilungsjugendwart |
| `members.view_member_health` | Gesundheitsangaben (verschlüsselt) | Jugendwart, Abteilungsjugendwart, Jugendleiter, Betreuer |

Gesundheitsangaben werden nie mit dem Mitglied ausgeliefert. Sie kommen nur über `GET/PUT /api/v1/members/{id}/health/`, nach erneuter Bestätigung bei jedem Abruf, und jeder Abruf oder jede Änderung landet im Export-Audit (`health_view`, `health_change`). Ändern verlangt zusätzlich `members.change_member`. Felder ohne Recht fehlen in Antworten und im Excel-Export und werden beim Speichern ignoriert.

**Update bestehender Installationen:** Die Migration erhält zunächst den bisherigen Stand. Gruppen und Konten mit Leserecht behalten Kontakt- und vertrauliche Felder, Gruppen mit Änderungsrecht bekommen das Gesundheitsrecht. Für die strengeren Standardrollen (Vorlagenversionen: Jugendwart/Abteilungsjugendwart 8, Jugendleiter/Betreuer 2) die Abweichungen unter **Rollenvorlagen** prüfen und angleichen, z. B. mit `python manage.py reconcile_role_groups --template-key supervisor --group-id <ID>`.

### Geburtsdatum

Ohne `members.view_member_birthday` verlässt das Datum den Server nicht. Die Regel steht in `members/field_access.py` und gilt für:

- **Liste und Profil:** `birthday` fehlt, `age` kommt immer. `?birthday=` findet nur Mitglieder, für die das Recht gilt. `ordering=birthday` wird ignoriert, sobald die Liste Mitglieder ohne dieses Recht enthält.
- **Exporte und Dokumente:** Die Spalte bleibt leer; eine Vorlage mit `{{ geburtsdatum }}` wird abgelehnt.
- **Anlegen und Bearbeiten:** Beim Anlegen darf das Datum eingetragen werden, danach zeigt die Anwendung nur das Alter. Beim Bearbeiten bleibt es unverändert, mitgeschickte Werte werden ignoriert.
- **Portalverwaltung:** Endet ein Elternzugriff mit dem 18. Geburtstag, fehlt der Tag (`end_hidden`). Verlängern setzt das Recht voraus, weil die Höchstdauer am Geburtstag hängt.
- **Änderungsprotokoll und Django-Admin:** Werte werden ausgeblendet; im Admin steht das Alter.

Nicht betroffen sind Eltern und Mitglieder im Portal (Portal-Freigabe „Geburtsdatum“), die eigenen Daten verknüpfter Betreuender, die Datenauskunft und Aufnahmeanträge (`admissions.view_application`).

**Update:** Die Migration `members.0048` gibt das Recht den Standardrollen Jugendwart, Abteilungsjugendwart und Jugendleiter und erhält deren Delegationsfreigabe. Eigene Rollen, Kopien und Einzelrechte bekommen es nicht.

## Tabellenansichten und Handykarten (#70)

`members.manage_member_table` erlaubt, Ansichten der Mitgliedertabelle für die Abteilung freizugeben und die Angaben auf den Handykarten festzulegen. Es gehört ab Version 15 zu Jugendwart und Abteilungsjugendwart, nicht zu Jugendleitern. Es gibt keine Daten frei: Spalten, Filter und Karten zeigen jedem nur, was die eigenen Rechte erlauben. Die Migration `members.0050` ergänzt das Recht in den beiden Standardrollen; eigene Rollen und Kopien bekommen es nicht.

## Kalender-Link der Abteilung

`participation.manage_department_calendar` erlaubt, Kalender-Links der Abteilung für andere Systeme (z. B. Alamos FE2) anzulegen, zu sehen und zu widerrufen. Es gehört ab Version 16 zu Jugendwart und Abteilungsjugendwart, nicht zu Jugendleitern oder zur Ausbildungsplanung; den Haken je Übung setzt, wer Übungen planen darf. Die Migration `participation.0009` ergänzt das Recht in den beiden Standardrollen; eigene Rollen und Kopien bekommen es nicht.

## Einträge und Elternrückmeldungen (#58)

`members.manage_parent_notes` („Kann Elternrückmeldungen lesen und schreiben“) ist sensibel und setzt `members.view_event` voraus. Es entscheidet, ob Einträge mit `parent_visible` überhaupt sichtbar sind, ob Einträge für Eltern freigegeben und Eintragstypen so voreingestellt werden dürfen und ob der Klartext abrufbar ist (zusätzlich Step-up, `ExportAudit`). Blöcke `entry_editor` (Einträge und Typen ohne Löschen) und `parent_note_writer` gehören ab Version 12 zu `youth_director` und `department_youth_director`. `members.delete_event` bleibt wie alle `delete_`-Rechte außerhalb der Standardrollen. Details: [parent-feedback.md](parent-feedback.md).

## Fachliche Bereiche

| Aufgabe | Passende Rolle und Grenze |
| --- | --- |
| Anwesenheit erfassen | Betreuer; Dienste und veröffentlichte Übungen der eigenen Abteilung lesen, Gesundheitsangaben für Notfälle, keine Kontaktdaten der Kinder und keine Stammdatenbearbeitung. |
| Material ausgeben/rücknehmen | Inventarverwaltung; minimale Personenauswahl, Lagerbewegungen und nachvollziehbare Gegenbuchungen im eigenen Bereich. |
| Bestellung und Wareneingang | Bestellverwaltung; Bestellung, Artikel und Eingangslager werden auf den tatsächlichen Bereich geprüft. Das Eingangsrecht erlaubt keine beliebigen Inventarbuchungen. |
| Inventur zählen | Inventurhelfer; zählt bei einer laufenden Inventur der Abteilung, sieht dabei nur die Zählpositionen und bucht nichts. Anlegen, Prüfen und Buchen bleibt bei der Inventarverwaltung. |
| Zentrale Kleiderkammer | Organisationsvariante Inventarverwaltung; kann Mitglieder aller Abteilungen auswählen. Organisationssicht allein genügt nicht. |
| Übungen planen | Ausbildungsplanung; Entwürfe und Planung im eigenen Bereich. Bibliotheksredaktion und Jugendwart verwalten die gemeinsame Bausteinbibliothek; Abteilungsjugendwarte (und jede Abteilungsrolle mit „Gemeinsame Bibliothek pflegen“) legen Bausteine an und bearbeiten ihre eigenen. |
| E-Mail senden | Separate E-Mail-Kommunikation; keine SMTP-/SSO-Konfiguration. |
| Konten und Integrationen verwalten | Systemadministration; Fachmodule zusätzlich zuweisen. |

Beispiel: Jugendleiter in Abteilung A plus Inventarverwaltung in B erlaubt Mitgliederdaten in A und Inventaränderungen in B. Eine zusätzliche Organisationssicht erweitert das Inventarschreibrecht aus B nicht. Zentrale Artikelkataloge sind fachlich lesbar, Änderungen verlangen ein globales Fachrecht. Ausgeben und Zurücknehmen zentraler Artikel aus zentralen Lagerorten an Mitglieder der eigenen Abteilung erlaubt bereits das Buchungsrecht der Abteilung.

## Installation und bestehende Gruppen

Vor einem Upgrade eine Sicherung erstellen. Der reguläre Installations- und Releaseablauf führt die Migrationen aus. Danach werden fehlende Standardvorlagen automatisch angelegt, sobald sämtliche Modellpermissions vorhanden sind. Damit greift derselbe Seed bei Docker-Start, Dev-Start und manueller Installation. Ein zusätzlicher manueller Seed ist für die erste Anlage nicht erforderlich; für Prüfung und Wiederholung steht der Command weiterhin zur Verfügung:

```sh
python manage.py migrate
python manage.py seed_role_templates --dry-run
python manage.py seed_role_templates
```

Der Seed erzeugt fehlende Vorlagen idempotent und vergibt keinem Konto eine Rolle. Vorhandene Gruppen werden weder aufgrund gleicher Anzeigenamen übernommen noch stillschweigend erweitert. Bei Katalogupdates zeigt **Rollenvorlagen** den Vergleich; eine Änderung wird dort ausdrücklich bestätigt. Die neuen Versionen ergänzen Delegation, administrative Zuweisung, Inventarkategorien/Gegenbuchung und Bestell-Wareneingang. Bestehende Installationen erhalten diese Rechte erst nach ausdrücklicher Übernahme.

Zur ausdrücklichen Bindung einer Altgruppe:

```sh
python manage.py reconcile_role_groups
python manage.py reconcile_role_groups --template-key supervisor --group-id GRUPPEN_ID
python manage.py reconcile_role_groups --template-key supervisor --group-id GRUPPEN_ID --apply --expected FINGERPRINT
```

Die erste Ausgabe zeigt Rechte, Benutzer-/Abteilungszuweisungen und externe Mapping-IDs; die zweite den konkreten Vergleich und Fingerprint. Die dritte bestätigt exakt diesen Zustand. Der Command ändert keine Gruppenpermissions, Benutzerzuweisungen oder Staff-Flags. Zusätzliche Rechte einer Altgruppe bleiben erhalten und müssen fachlich geprüft werden. Unzulässige Mischungen von Organisations- und Abteilungszuweisungen werden abgewiesen.

Die Herkunftsmigration erhält alte unmarkierte Zuordnungen als **Lokal**. Sie errät nicht, ob ein früherer Login sie extern erzeugt hat. Solche lokalen Altzuordnungen nach Prüfung ausdrücklich entfernen, wenn künftig ausschließlich das externe Mapping entscheiden soll. Externe Mappings wählen dieselben aktiven Vorlagen und den passenden Bereich. Ungebundene alte Gruppen müssen zuerst abgeglichen werden. LDAP-Spiegelung sämtlicher Rohgruppen ist abgeschaltet, damit unabhängige lokale Rollen erhalten bleiben.

## Technischer Prüfvertrag

Die Zuweisungs-API bietet `role-assignments/options/`, `preview/`, `apply/` und `explain/`. `apply` benötigt den aktuellen Vorschau-Fingerprint; Konflikte liefern HTTP 409 und verändern keine Daten. Rollenwechsel und Quellprojektion erfolgen atomar unter Benutzer-/Gruppensperren. Berechtigungsquelle bleiben Django-Permissions in globalen Gruppen beziehungsweise `UserDepartmentRole.groups`. Die Herkunftszeilen erklären und erhalten deren unabhängige Quellen.

Anmeldung und aktuelle Bestätigung: [Sitzungen und MFA](../operations/session-auth.md). Bereichsarchitektur: [Abteilungen und Rechte](../architecture/departments-and-permissions.md). Die [Roadmap](../planning/security-ux-design-roadmap.md) dokumentiert ausgeführte Prüfungen und Betreibergrenzen. Ein echter LDAP-/OIDC-Anbieter muss mit der jeweiligen Betreiberkonfiguration geprüft werden; die Rollenabnahme verwendet fiktive lokale Daten und automatisierte Anbieterantworten.
