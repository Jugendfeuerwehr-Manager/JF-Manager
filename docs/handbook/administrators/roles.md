# Rollen und Berechtigungen

Stand: 10.12.2026. Die folgende Übersicht erklärt die 17 ausgelieferten Vorlagen. Rollen addieren sich innerhalb des zugewiesenen Bereichs. Systemadministration verwaltet Konten, Integrationen und Konfiguration; fachlichen Zugriff erhält sie durch zusätzliche Rollen. Staff allein ist kein Fachrecht.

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

![Rollen einer Person ändern: Auswahl für einen Ort mit Vorschau der Rechte](../images/rights-roles.png)

*Mira Brandt bekommt in Musterstadt-Mitte zusätzlich die Rolle Betreuer. Vor dem Übernehmen steht, welche Rechte dazukommen.*

Rollen aus LDAP oder Single Sign-On tragen ein Schloss. Sie lassen sich hier nicht entfernen, sondern nur über die zugehörige Zuordnung oder den Anbieter. Leitungen sehen und vergeben nur Rollen, die für ihre Abteilungen freigegeben sind.

Aus Sicht einer Abteilung geht es auch: Unter **Abteilungen** zeigt jede Abteilung ihr Team. Dort nimmst du Personen auf, gibst ihnen Rollen und entfernst sie wieder.

## Ausnahmen für eine Person

Reicht keine Rolle aus, gibst du einzelne Rechte unter **Ausnahmen** (früher „Einzelrechte“). Sie gelten **nur in einer Abteilung** oder **in jeder eigenen Abteilung**.

1. **Ausnahmen bearbeiten** öffnen und wählen, wo sie gelten.
2. Rechte wie bei einer Rolle setzen. Was ein Recht voraussetzt, wird mitgesetzt.
3. **Speichern**.

![Ausnahmen für eine Abteilung mit Stufen und Sonderrechten](../images/rights-individual.png)

Ausnahmen vergibt nur, wer Rollen administrativ zuweist. Wer kein Superuser ist, kann nur Rechte weitergeben, die er selbst hat, und keine Verwaltungsrechte (Konten, Rollen, Einstellungen). Änderungen an Rollen lassen Ausnahmen unberührt.

## Was darf diese Person?

**Was darf …?** fasst Rollen und Ausnahmen je Ort zusammen: ansehen (Auge), anlegen und ändern (Stift), löschen (Papierkorb), dazu Sonderrechte wie Exportieren. Unter **Nachschlagen** findest du ein einzelnes Recht und die Rolle, aus der es stammt. Bei Superusern steht ein Hinweis, dass sie unabhängig von Rollen alles dürfen.

![„Was darf Mira?“ mit Stufen je Thema](../images/rights-effective.png)

## Rollen anpassen und anlegen

Unter **Rollen** stehen die Rollen je Abteilung, für die ganze Organisation und archivierte Rollen. Eine Rolle zeigt, wer sie hat und was sie erlaubt.

![Rolle Betreuer mit den Personen, die sie haben](../images/role-templates.png)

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

![Stufen und Sonderrechte im Bereich Mitglieder](../images/role-templates-rights.png)

Vor dem Speichern nennt die Leiste unten alle Änderungen und wie viele Personen betroffen sind. Geänderte Rechte wirken nach dem Speichern sofort für alle mit dieser Rolle.

## Delegation freigeben

Bei Rollen je Abteilung bedeutet **Abteilungsleitungen dürfen sie vergeben**: Berechtigte Leitungen können die Rolle an andere Personen ihrer Abteilung vergeben, ohne deren Rechte zu verändern. Der Schalter allein erteilt noch keine Freigabe; dazu dient **Jetzt freigeben** darunter. Die Freigabe gilt für genau die aktuellen Rechte; jede Rechteänderung macht sie unwirksam. Organisations-, administrative und anonymisierende beziehungsweise löschende Rollen werden nicht als untergeordnete Fachrolle freigegeben.

Der Jugendwart kann Abteilungsjugendwarte und freigegebene untergeordnete Rollen zuweisen. Der Abteilungsjugendwart kann freigegebene Fachrollen seiner Abteilung zuweisen. Organisationsrollen einschließlich Jugendwart und Systemadministration vergibt ausschließlich die Systemadministration. Jugendleiter und Betreuer besitzen selbst kein Delegationsrecht.

## Entfernen und Herkunft verstehen

Die Erklärung kennzeichnet **Lokal**, **LDAP** und **OIDC**. Eine lokale Rolle wird bei der Person über **Ändern** ausgeschaltet. Besteht dieselbe Rolle zusätzlich aus einer externen Quelle, zeigt die Vorschau, dass diese wirksam bleibt. Eine externe Rolle wird über das zugehörige Mapping beziehungsweise den Anbieter entzogen; lokales Entfernen überschreibt sie nicht. LDAP- und OIDC-Quellen sind voneinander unabhängig. Mappinglöschung entzieht ihre eigenen Quellen unmittelbar. Bei fehlender Gruppenzugehörigkeit wirkt die konfigurierte Entzugsregel beim nächsten erfolgreichen Login.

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
