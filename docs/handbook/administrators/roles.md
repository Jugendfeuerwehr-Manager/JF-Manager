# Rollen und Berechtigungen

Stand: 10.12.2026. Die folgende Übersicht erklärt die 17 ausgelieferten Vorlagen. Rollen addieren sich innerhalb des zugewiesenen Bereichs. Systemadministration verwaltet Konten, Integrationen und Konfiguration; fachlichen Zugriff erhält sie durch zusätzliche Rollen. Staff allein ist kein Fachrecht.

## Benutzer & Rechte

Konten, Rollen, Einzelrechte und Rollenvorlagen liegen an einer Stelle: **Verwaltung → Benutzer & Rechte** (`/users`). Die früheren Seiten **Rollen und Rechte** (`/roles`) und **Rollenvorlagen** (`/role-templates`) leiten dorthin weiter. Die Seite hat drei Reiter:

- **Benutzer**: Konten, darunter je Person Rollen, Einzelrechte und die Übersicht „Was darf …?“.
- **Abteilungen**: die Abteilungen der Organisation.
- **Rollenvorlagen**: Vorlagen ansehen, anpassen, kopieren und neu anlegen.

Wer keine Konten verwaltet, sieht nur den Reiter **Benutzer**: oben die eigenen Rechte, und, wer Rollen weitergeben darf, die Personen der eigenen Abteilungen. Administrierende und delegierende Leitungen benötigen Mehrfaktor-Anmeldung; ist die Bestätigung abgelaufen, fragt die Anwendung vor einer geschützten Aktion erneut.

## Einer Person Rollen geben

1. Unter **Benutzer** die Person auswählen. Das eigene Konto lässt sich nur ansehen, nicht ändern. Deaktivierte Konten werden nur angezeigt.
2. Im Abschnitt **Rollen** steht jede Rollenvorlage als Zeile, jede Abteilung als Spalte. Organisationsrollen haben eine eigene Spalte **Ganze Organisation**. Ein gesetztes Kästchen heißt: Diese Rolle gilt für die Person in dieser Abteilung.
3. Kästchen setzen oder entfernen. Ein Klick auf den Namen einer Vorlage zeigt rechts, was diese Rolle erlaubt und in welchen Abteilungen die Person sie schon hat.
4. Unten zeigt eine Leiste alle ungespeicherten Änderungen (`+` hinzu, `−` weg). **Speichern** prüft jede Änderung gegen den aktuellen Stand und übernimmt sie; **Verwerfen** setzt alles zurück. Hat sich zwischenzeitlich etwas geändert, bleibt die betroffene Änderung offen und wird gemeldet.

![Rollentabelle einer Person mit Abteilungsspalten und einer ungespeicherten Änderung](../images/rights-roles.png)

*Mira Brandt hat Ausbildungsplanung in zwei Abteilungen und Bibliotheksredaktion für die ganze Organisation. Neu angehakt, aber noch nicht gespeichert: Betreuer in Musterstadt-Mitte. Darunter steht, was die gewählte Rolle erlaubt.*

Gestrichelte Kästchen kommen aus LDAP oder OIDC. Sie lassen sich hier nicht entfernen, sondern nur über das zugehörige Mapping oder den Anbieter. Leitungen sehen und vergeben nur Rollen, die für ihre Abteilungen freigegeben sind.

## Einzelrechte

Für Ausnahmen, die keine Rolle abdeckt, gibt es **Einzelrechte**. Ein Einzelrecht gilt entweder **nur in einer Abteilung** oder **in der ganzen Organisation** (also in jeder Abteilung, der die Person angehört).

1. **Einzelrechte bearbeiten** öffnen und oben wählen, wo die Rechte gelten.
2. Rechte wie in den Rollenvorlagen setzen. Ein Klick auf ein Recht erklärt rechts, was es erlaubt, was es nicht erlaubt, wo es wirkt und welches Recht es voraussetzt. Voraussetzungen werden automatisch mitgesetzt.
3. **Speichern**. Einzelne Rechte lassen sich in der Liste auch direkt **Entfernen**.

![Einzelrechte für eine Abteilung mit Erklärung des gewählten Rechts](../images/rights-individual.png)

*Einzelrecht „Mitglieder · Ansehen“ nur in Musterstadt-Mitte. Rechts steht, was das Recht erlaubt, was nicht und wo es wirkt.*

Einzelrechte vergibt nur, wer Rollen administrativ zuweist. Wer kein Superuser ist, kann nur Rechte weitergeben, die er selbst hat, und keine Verwaltungsrechte (Konten, Rollen, Einstellungen). Rollenzuweisungen lassen Einzelrechte unberührt.

## Was darf diese Person?

Der Abschnitt **Was darf …?** setzt Rollen und Einzelrechte zusammen: je Recht eine Zeile mit kurzer Erklärung, je Abteilung eine Spalte mit der Quelle (Rollenname oder **Einzelrechte**). Ungespeicherte Rollenänderungen sind bereits eingerechnet. **Nur sensible** zeigt die Rechte auf besonders geschützte Daten, etwa Gesundheitsangaben. Bei Superusern steht ein Hinweis, dass sie unabhängig von Rollen alles dürfen.

![Übersicht „Was darf Mira?“ mit Quellen je Abteilung](../images/rights-effective.png)

*Gefiltert auf „Ansehen“: Jede Zeile nennt das Recht in Alltagssprache, jede Spalte die Rolle oder das Einzelrecht, aus dem es stammt.*

## Rollenvorlagen bearbeiten und anlegen

Unter **Rollenvorlagen** stehen links die Standardvorlagen, eigene Vorlagen und archivierte Vorlagen.

![Rollenvorlage Betreuer mit Name, Bereich, Beschreibung und Delegation](../images/role-templates.png)

- **Neue Rollenvorlage**: Name, Beschreibung und Bereich (**je Abteilung** oder **für die ganze Organisation**) eintragen, Rechte setzen, speichern. Der Bereich ist danach fest.
- **Kopieren** legt eine eigenständige Kopie mit denselben Rechten an, ohne Zuweisungen und ohne Freigabe.
- **Auf Standard zurücksetzen** übernimmt bei Standardvorlagen die Rechte der aktuellen ausgelieferten Version in den Entwurf. Gespeichert wird erst mit **Speichern**.
- **Archivieren** verhindert neue Zuweisungen; bestehende bleiben wirksam.

Die Rechte stehen nach Bereichen (Mitglieder, Dienste und Ausbildung, Material, …) mit den Spalten Ansehen, Anlegen, Ändern, Löschen, **Weitere** (Sonderrechte wie Exportieren oder Gesundheit) und **Alle**. Rot markierte Objekte und Rechte betreffen sensible Daten. Die Suche, **Nur gesetzte** und **Systeminterne zeigen** helfen beim Finden. Ein Klick auf ein Recht erklärt es rechts.

![Rechte einer Vorlage mit Erklärung des angeklickten Rechts](../images/role-templates-rights.png)

*Haken für Ansehen, Anlegen, Ändern und Löschen, Sonderrechte wie „Gesundheit“ daneben. Rechts die Erklärung zu „Anwesenheit · Ansehen“.*

Vor dem Speichern zeigt die Leiste unten alle Änderungen und wie viele Zuweisungen betroffen sind. Rechteänderungen wirken nach dem Speichern sofort für alle Personen mit dieser Rolle.

## Delegation freigeben

Bei Abteilungsvorlagen bedeutet **Abteilungsleitungen dürfen diese Rolle nach Freigabe in ihrer Abteilung vergeben**: Berechtigte Leitungen können die Rolle an andere Personen ihrer Abteilung vergeben, ohne deren Rechte zu verändern. Das Häkchen allein erteilt noch keine Freigabe; dazu dient **Für Abteilungsleitungen freigeben**. Die Freigabe gilt für genau die aktuellen Rechte; jede Rechteänderung macht sie unwirksam. Organisations-, administrative und anonymisierende beziehungsweise löschende Rollen werden nicht als untergeordnete Fachrolle freigegeben.

Der Jugendwart kann Abteilungsjugendwarte und freigegebene untergeordnete Rollen zuweisen. Der Abteilungsjugendwart kann freigegebene Fachrollen seiner Abteilung zuweisen. Organisationsrollen einschließlich Jugendwart und Systemadministration vergibt ausschließlich die Systemadministration. Jugendleiter und Betreuer besitzen selbst kein Delegationsrecht.

## Entfernen und Herkunft verstehen

Die Erklärung kennzeichnet **Lokal**, **LDAP** und **OIDC**. Eine lokale Rolle wird in der Rollentabelle der Person entfernt und gespeichert. Besteht dieselbe Rolle zusätzlich aus einer externen Quelle, zeigt die Vorschau, dass diese wirksam bleibt. Eine externe Rolle wird über das zugehörige Mapping beziehungsweise den Anbieter entzogen; lokales Entfernen überschreibt sie nicht. LDAP- und OIDC-Quellen sind voneinander unabhängig. Mappinglöschung entzieht ihre eigenen Quellen unmittelbar. Bei fehlender Gruppenzugehörigkeit wirkt die konfigurierte Entzugsregel beim nächsten erfolgreichen Login.

Archivieren verhindert neue Zuweisungen und erhält bestehende Rechte. Für einen Entzug deshalb die einzelnen Zuweisungen beziehungsweise externen Mappings bearbeiten. Vorlagen duplizieren erzeugt eine eigenständige, noch nicht freigegebene Rolle. Rechteänderungen einer bereits zugewiesenen Gruppe wirken unmittelbar auf deren Personen; vorher den Soll/Ist-Vergleich und die Zuweisungszahlen prüfen.

## Fachliche Bereiche

| Aufgabe | Passende Rolle und Grenze |
| --- | --- |
| Anwesenheit erfassen | Betreuer; Dienste und veröffentlichte Übungen der eigenen Abteilung lesen, keine Stammdatenbearbeitung. |
| Material ausgeben/rücknehmen | Inventarverwaltung; minimale Personenauswahl, Lagerbewegungen und nachvollziehbare Gegenbuchungen im eigenen Bereich. |
| Bestellung und Wareneingang | Bestellverwaltung; Bestellung, Artikel und Eingangslager werden auf den tatsächlichen Bereich geprüft. Das Eingangsrecht erlaubt keine beliebigen Inventarbuchungen. |
| Inventur zählen | Inventurhelfer; zählt bei einer laufenden Inventur der Abteilung, sieht dabei nur die Zählpositionen und bucht nichts. Anlegen, Prüfen und Buchen bleibt bei der Inventarverwaltung. |
| Zentrale Kleiderkammer | Organisationsvariante Inventarverwaltung; kann Mitglieder aller Abteilungen auswählen. Organisationssicht allein genügt nicht. |
| Übungen planen | Ausbildungsplanung; Entwürfe und Planung im eigenen Bereich. Bibliotheksredaktion und Jugendwart verwalten die gemeinsame Bausteinbibliothek; Abteilungsjugendwarte (und jede Abteilungsrolle mit „Gemeinsame Bibliothek pflegen“) legen Bausteine an und bearbeiten ihre eigenen. |
| E-Mail senden | Separate E-Mail-Kommunikation; keine SMTP-/SSO-Konfiguration. |
| Rückmeldungen für Eltern | Einzelrecht **Elternrückmeldungen** (sensibel, in Jugendwart und Abteilungsjugendwart ab Vorlagenversion 12). Erlaubt, Einträge für Eltern sichtbar zu machen, solche Einträge zu sehen und ihren Text nach Bestätigung einzublenden (protokolliert). Löschen von Einträgen ist ein eigenes Einzelrecht und in keiner Standardrolle. |
| Konten und Integrationen verwalten | Systemadministration; Fachmodule zusätzlich zuweisen. |

Beispiel: Jugendleiter in Abteilung A plus Inventarverwaltung in B erlaubt Mitgliederdaten in A und Inventaränderungen in B. Eine zusätzliche Organisationssicht erweitert das Inventarschreibrecht aus B nicht. Zentrale Artikelkataloge sind fachlich lesbar, Änderungen verlangen ein globales Fachrecht. Ausgeben und Zurücknehmen zentraler Artikel aus zentralen Lagerorten an Mitglieder der eigenen Abteilung erlaubt bereits das Buchungsrecht der Abteilung.


## Die 17 Standardrollen

| Vorlage | Bereich | Für welche Aufgaben? |
| --- | --- | --- |
| Jugendwart | Organisation | Fachliche Leitung über Abteilungen, einschließlich Export und Delegation |
| Abteilungsjugendwart | Abteilung | Fachliche Leitung im eigenen Bereich, einschließlich Export und Delegation |
| Jugendleiter | Abteilung | Mitglieder/Eltern lesen, Listen und Dienste bearbeiten, Übungen planen |
| Betreuer | Abteilung | Stammdaten und veröffentlichte Dienste/Übungen lesen, Anwesenheit erfassen |
| Inventarverwaltung | Abteilung | Ausstattung, Lager und Ausleihen im Bereich verwalten, Inventuren anlegen, prüfen und buchen |
| Inventurhelfer | Abteilung | Bei einer Inventur der Abteilung zählen |
| Inventarverwaltung (Organisation) | Organisation | Zentrale Ausstattung einschließlich Personenauswahl über Abteilungen |
| Bestellverwaltung | Abteilung | Beschaffung und Wareneingang im Bereich |
| Bestellverwaltung (Organisation) | Organisation | Beschaffung und Wareneingang über Abteilungen |
| E-Mail-Kommunikation | Abteilung | Mitglieder lesen, Nachrichten versenden und Verlauf prüfen |
| E-Mail-Kommunikation (Organisation) | Organisation | Kommunikation über Abteilungen |
| Ausbildungsplanung | Abteilung | Übungen und Gruppenplanung im Bereich |
| Ausbildungsplanung (Organisation) | Organisation | Übungen über Abteilungen planen |
| Bibliotheksredaktion | Organisation | Gemeinsame Ausbildungsbausteine, Kategorien und Tags |
| Qualifikationsverwaltung | Abteilung | Nachweise und Sonderaufgaben im Bereich |
| Qualifikationsverwaltung (Organisation) | Organisation | Nachweise und Sonderaufgaben über Abteilungen |
| Systemadministration | Organisation | Konten, Abteilungen, Rollen und Konfiguration; Fachrollen separat |

Beispiel für zwei getrennte Aufgaben: Eine Jugendleiterin, die zusätzlich Eltern anschreibt, erhält Jugendleiter und E-Mail-Kommunikation für dieselbe Abteilung. Für eine Person in der zentralen Kleiderkammer genügt je nach Auftrag die Organisationsvariante Inventarverwaltung; sie braucht nicht pauschal Systemadministration.

Bestehende Gruppen werden bei einem Update nicht automatisch zu Standardrollen erweitert. Beispiel: Mit der Inventur haben die Vorlagen der Inventarverwaltung Version 3; erst nach **Auf Standard zurücksetzen** und **Speichern** in den Rollenvorlagen dürfen bestehende Inventarverwaltungen Inventuren anlegen und buchen. Katalogänderungen ausdrücklich vergleichen und übernehmen. Ebenso bekommen Jugendwart und Abteilungsjugendwart Einträge und Elternrückmeldungen (Version 12) sowie die Dokumentvorlagen für Urkunden und Serienbriefe (Version 13) erst nach dieser Übernahme. [Technische Upgrade- und Abgleichanleitung](../../domains/roles-and-permissions.md#installation-und-bestehende-gruppen) enthält die Verfahren für Altbestände.
