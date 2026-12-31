# Beispiele für die Ersteinrichtung

Fünf Organisationen, vom einzelnen Ortsteil bis zur Gemeinde mit neun Abteilungen. Such dir das Beispiel, das euch am nächsten kommt, und passe Namen und Gruppen an. Alle Orte und Namen sind erfunden.

| Ihr seid … | Abteilungen im Beispiel |
| --- | --- |
| [eine einzelne Jugendfeuerwehr](#eine-einzelne-jugendfeuerwehr) | 1 |
| [eine Feuerwehr mit mehreren Ortsteilen, nur Jugend](#mehrere-ortsteile-nur-jugend) | 3 |
| [eine Feuerwehr mit Jugend, Einsatzabteilung und Spielmannszug](#ein-ortsteil-mit-jugend-einsatzabteilung-und-spielmannszug) | 3 |
| [eine Feuerwehr mit mehreren Ortsteilen und je drei Abteilungen](#mehrere-ortsteile-mit-jugend-einsatz-und-altersabteilung) | 9 |
| [ein Sportverein mit mehreren Mannschaften](#ein-sportverein-mit-mehreren-mannschaften) | 4 |

## Abteilung oder Gruppe?

Eine **Abteilung** hat eigene Mitglieder, Dienste und ein eigenes Team. Wer dort keine Rolle hat, sieht ihre Mitglieder nicht. Eine **Gruppe** teilt die Mitglieder einer Abteilung ein und schränkt niemanden ein: Wer die Abteilung sieht, sieht alle ihre Gruppen.

- Nimm Abteilungen, wenn verschiedene Leute zuständig sind und nur ihre eigenen Mitglieder sehen sollen.
- Nimm Gruppen, wenn dasselbe Team alle betreut oder ihr regelmäßig zusammen nach einem Stationsplan übt. Eine Übung mit [Rotation](../operators/training.md#rotation) kann nur Gruppen derselben Abteilung einteilen.

Abteilungen stehen nebeneinander, eine Abteilung unter einer anderen gibt es nicht. Betreut jemand drei Abteilungen, bekommt die Person in jeder davon eine Rolle.

Rollen für die **ganze Organisation**, etwa **Jugendwart**, gelten in jeder Abteilung, also auch in der Einsatzabteilung. Vergib sie nur an Personen, die alles sehen dürfen.

## Reihenfolge für alle Beispiele

1. Unter **Einstellungen → Abteilungen** die Abteilungen anlegen. Das Kürzel darf höchstens 10 Zeichen haben. Die Liste ist alphabetisch, deshalb helfen Namen mit gleichem Anfang.
2. Bei Bedarf unter **Einstellungen → Rollen** eine Standardrolle [kopieren und umbenennen](roles.md#rollen-anpassen-und-anlegen).
3. Unter **Einstellungen → Personen** die Konten anlegen und [Rollen zuweisen](roles.md#einer-person-rollen-geben).
4. In der Mitgliederverwaltung unter **Gruppen** die Gruppen jeder Abteilung anlegen. Sollen Mitglieder in mehreren Gruppen sein, vorher [die Einstellung dazu](settings.md#gruppen-eine-oder-mehrere-pro-mitglied) ändern.
5. Ein Mitglied je Abteilung anlegen und mit dem Konto einer Betreuungsperson prüfen, was sie sieht. Danach den Rest erfassen.

Die Rolle **Systemadministration** verwaltet Konten und Einstellungen, enthält aber keine Rechte an Mitgliedern oder Diensten. Wer beides macht, braucht zusätzlich eine Fachrolle.

## Eine einzelne Jugendfeuerwehr

Die Jugendfeuerwehr Musterdorf hat 18 Mitglieder und ein Team von fünf Leuten.

| Abteilung | Gruppen |
| --- | --- |
| Jugendfeuerwehr Musterdorf | Jüngere, Ältere, Leistungsspange |

| Person | Rolle in der Abteilung |
| --- | --- |
| Jugendwartin | Abteilungsjugendwart, dazu Systemadministration für die Organisation |
| Stellvertreter | Jugendleiter |
| Drei Betreuende | Betreuer |

Lege auch dann eine Abteilung an, wenn ihr nur eine habt. Die Rollen Abteilungsjugendwart, Jugendleiter und Betreuer lassen sich nur in einer Abteilung vergeben. Außerdem brauchst du sie, um einen Dienst [gleich im Ausbildungskalender anzulegen](../operators/services.md#einen-dienst-dokumentieren).

Wer für die Leistungsspange übt, bleibt nebenbei in seiner Altersgruppe. Stelle die Abteilung dafür auf **Mehrere Gruppen erlaubt**.

Kommt später eine Kinderfeuerwehr oder die Einsatzabteilung dazu, legst du eine weitere Abteilung an. Die vorhandenen Daten bleiben, wo sie sind.

## Mehrere Ortsteile, nur Jugend

Die Gemeinde Musterstadt hat Jugendfeuerwehren in Mitte, Nord und Süd. Jeder Ortsteil hat eine eigene Leitung und eigene Übungsabende.

| Abteilung | Kürzel | Gruppen |
| --- | --- | --- |
| Jugendfeuerwehr Mitte | MITTE | Gruppe 1, Gruppe 2 |
| Jugendfeuerwehr Nord | NORD | Jüngere, Ältere |
| Jugendfeuerwehr Süd | SUED | keine, dort üben alle zusammen |

| Person | Rolle | Gilt in |
| --- | --- | --- |
| Gemeindejugendwart | Jugendwart | ganze Organisation |
| Leitung eines Ortsteils | Abteilungsjugendwart | eigener Ortsteil |
| Betreuerin, die in Nord und Süd hilft | Betreuer | Nord und Süd |
| Kleiderwart der Gemeinde | Inventarverwaltung (Organisation) | ganze Organisation |

**Gemeinsame Termine:** Für ein Zeltlager oder eine Versammlung legt der Gemeindejugendwart einen Dienst mit der Abteilung **Alle Abteilungen (gemeinsamer Dienst)** an. Jeder Ortsteil erfasst dort die Anwesenheit seiner eigenen Mitglieder.

**Gemeinsame Kleiderkammer:** Lege Lagerort und Artikel als **zentral** an. Leitungen, die selbst Kleidung ausgeben sollen, bekommen zusätzlich **Inventarverwaltung (Abteilung)**. Mehr dazu unter [Lagerorte teilen](../operators/inventory.md#lagerorte-teilen).

**Umzug in einen anderen Ortsteil:** Der Gemeindejugendwart ändert beim Mitglied die Abteilung. Ein Austritt ist das nicht.

**Jahresmeldung:** Jede Abteilung hat ihre eigene. Trage unter **Mitglieder › Jahresmeldung › Organisation** je Ortsteil die Organisations-ID der DJF ein.

Üben die Ortsteile jede Woche zusammen und teilen sich ein Team, ist eine Abteilung mit den Gruppen Mitte, Nord und Süd einfacher. Dann sieht das Team aber alle Mitglieder, und es gibt eine gemeinsame Jahresmeldung.

## Ein Ortsteil mit Jugend, Einsatzabteilung und Spielmannszug

Die Feuerwehr Musterdorf hat ein Gerätehaus und drei Abteilungen mit eigener Leitung.

| Abteilung | Kürzel | Gruppen |
| --- | --- | --- |
| Jugendfeuerwehr | JF | Jüngere, Ältere |
| Einsatzabteilung | EINSATZ | 1. Zug, 2. Zug |
| Spielmannszug | SPIEL | Flöten, Trommeln, Anfänger |

| Person | Rolle | Gilt in |
| --- | --- | --- |
| Kommandant | Jugendwart | ganze Organisation |
| Jugendwartin | Abteilungsjugendwart | Jugendfeuerwehr |
| Ausbilder | Ausbildungsplanung | Einsatzabteilung |
| Leitung Spielmannszug | Abteilungsleitung (Kopie von Abteilungsjugendwart) | Spielmannszug |

Die Rolle des Kommandanten heißt im Standard „Jugendwart“, weil sie die fachliche Leitung über alle Abteilungen enthält. Passt der Name nicht, kopiere sie und nenne die Kopie „Wehrleitung“. Die Jugendwartin bekommt absichtlich nur **Abteilungsjugendwart**, sonst sähe sie auch die Mitglieder der Einsatzabteilung.

**In zwei Abteilungen:** Wer in der Jugend ist und im Spielmannszug trommelt, gehört zu beiden Abteilungen. Es bleibt ein Datensatz, Adresse und Eltern werden einmal gepflegt.

**Übertritt in den Einsatz:**

1. Stelle einmalig unter **Mitglieder › Jahresmeldung › Organisation** für die Einsatzabteilung die Art **Einsatzabteilung** und für den Spielmannszug die Art **Sonstige Abteilung** ein.
2. Beim Übertritt ersetzt der Kommandant im Mitglied die Abteilung Jugendfeuerwehr durch Einsatzabteilung. Das kann nur, wer Mitglieder in der ganzen Organisation bearbeiten darf. Erfasse keinen Austritt, siehe [Wechsel in die Einsatzabteilung](../operators/members.md#wechsel-in-die-einsatzabteilung-oder-eine-andere-abteilung).
3. Ist die Person auch im Spielmannszug, bleibt diese Abteilung einfach stehen. Der Wechsel zählt trotzdem als **Abgang in die Einsatzabteilung**.

Für den Spielmannszug erstellst du keine Jahresmeldung.

**Gemeinsames Gerätehaus:** Lege es als zentralen Lagerort an. Jede Abteilung lagert dort ihr eigenes Material und zählt bei der Inventur nur dieses.

## Mehrere Ortsteile mit Jugend, Einsatz und Altersabteilung

Die Feuerwehr Musterstadt hat drei Ortsteile. In jedem gibt es eine Jugendfeuerwehr, eine Einsatzabteilung und eine Alters- und Ehrenabteilung. Das ergibt neun Abteilungen. Mit dem Ortsteil am Anfang des Namens stehen sie in der Liste beieinander:

| Ortsteil | Jugend | Einsatz | Alters- und Ehrenabteilung |
| --- | --- | --- | --- |
| Mitte | Mitte Jugend (MITTE-JF) | Mitte Einsatz (MITTE-EA) | Mitte Alter und Ehren (MITTE-AE) |
| Nord | Nord Jugend (NORD-JF) | Nord Einsatz (NORD-EA) | Nord Alter und Ehren (NORD-AE) |
| Süd | Süd Jugend (SUED-JF) | Süd Einsatz (SUED-EA) | Süd Alter und Ehren (SUED-AE) |

| Person | Rolle | Gilt in |
| --- | --- | --- |
| Gemeindebrandmeisterin und Stellvertretung | Wehrleitung (Kopie von Jugendwart) | ganze Organisation |
| Gemeindejugendwart | Abteilungsjugendwart | Mitte Jugend, Nord Jugend, Süd Jugend |
| Ortsbrandmeister Nord | Abteilungsleitung (Kopie von Abteilungsjugendwart) | alle drei Abteilungen in Nord |
| Jugendwartin Nord | Abteilungsjugendwart | Nord Jugend |
| Betreuer Nord, selbst im Einsatzdienst | Betreuer | Nord Jugend |

Der Gemeindejugendwart bekommt hier drei Rollen in den Jugendabteilungen. Mit der Rolle **Jugendwart** für die ganze Organisation sähe er auch Einsatz- und Altersabteilungen.

**Von der Jugend bis zur Altersabteilung** behält ein Mitglied denselben Datensatz, nur die Abteilung ändert sich. Den Wechsel trägt jemand aus der Wehrleitung ein, weil dafür eine Rolle für die ganze Organisation nötig ist. Lege vorher fest, wer das macht.

**Jahresmeldung:** Stelle bei allen drei Einsatzabteilungen die Art **Einsatzabteilung** ein. Dann zählt der Wechsel von Nord Jugend zu Nord Einsatz richtig. Die Altersabteilungen bekommen die Art **Sonstige Abteilung**, für sie erstellst du keine Meldung.

Kümmert sich eine Person um alle Senioren, reicht eine gemeinsame Alters- und Ehrenabteilung mit den Gruppen Mitte, Nord und Süd. Dann sind es sieben Abteilungen.

## Ein Sportverein mit mehreren Mannschaften

Der TSV Musterstadt spielt Volleyball. Jede Mannschaft hat eigene Trainer und teilt sich im Training in Gruppen auf.

| Abteilung | Kürzel | Gruppen |
| --- | --- | --- |
| Volleyball U14 | U14 | Anfänger, Fortgeschrittene |
| Volleyball U16 | U16 | Zuspiel, Angriff, Abwehr |
| Volleyball U18 | U18 | Zuspiel, Angriff, Abwehr |
| Volleyball Damen | DAMEN | Stammkader, Aufbautraining |

Kopiere zuerst drei Rollen und gib ihnen passende Namen:

| Neue Rolle | Kopie von | Gilt in |
| --- | --- | --- |
| Trainer | Abteilungsjugendwart | eigener Mannschaft |
| Co-Trainer | Betreuer | eigener Mannschaft |
| Vorstand | Jugendwart | ganzem Verein |

Jan Keller trainiert die U16 und hilft bei der U18 aus: **Trainer** in U16, **Co-Trainer** in U18. Bei den Damen hat Jan keine Rolle und sieht deren Mitglieder nicht. Soll der Vorstand nur lesen, setze in seiner Rolle die Stufen auf **Ansehen**.

**Bezeichnungen:** Unter **Einstellungen → Auftritt → Bezeichnungen** änderst du die Namen der Module, zum Beispiel „Dienstbuch“ in „Trainings“, und den Begriff für Betreuende in „Trainer“.

**Zwei Mannschaften:** Eine Spielerin, die in U16 und U18 antritt, gehört zu beiden Abteilungen und hat in jeder ihre Gruppe.

**Gemeinsames Training:** Üben U16 und U18 regelmäßig zusammen an Stationen, führe sie als Gruppen in einer Abteilung. Für ein gemeinsames Turnier reicht ein Dienst für **Alle Abteilungen**.

**Weitere Sportarten:** Stelle die Sportart an den Anfang, etwa „Handball C-Jugend“. So bleiben die Mannschaften in der Liste zusammen.

**Jahresmeldung ausschalten:** Sie ist für die Deutsche Jugendfeuerwehr. Schalte sie unter **Einstellungen → Module** ab, dann verschwinden auch die Fragen zur Statistik bei Austritten und Trainings.
