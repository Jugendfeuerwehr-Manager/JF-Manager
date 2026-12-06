# Inventar, Ausleihen und Bestellungen

## Inventar, Einkleidung und Rückgaben

Unter **Inventar** findest du Übersicht, Ausgabe, Ausgegeben, Bestand, Artikel, Lagerorte, Kategorien, Verlauf und Bestellungen.

### Ausrüstung ausgeben

1. Prüfe Artikel, Größe beziehungsweise Variante und verfügbaren Bestand am passenden Lagerort.
2. Öffne **Ausgabe** und wähle das Mitglied.
3. Wähle die auszugebenden Artikel und Mengen und bestätige die Ausgabe.
4. Prüfe die Zuordnung anschließend unter **Ausgegeben** oder im Mitgliederprofil unter **Ausrüstung**.

Statt zu scannen, kannst du im Ausgabedialog einen **Code** eingeben (Größe, Nummer, Barcode oder Inventarnummer); der passende Artikel und die Größe werden übernommen. Je Zeile siehst du, wie viel verfügbar, bereits ausgegeben und nachbestellt ist.

Bei einer Rückgabe öffne **Rücknahme**: Wähle das Mitglied und trage je Artikel die zurückgegebene Menge ein (auch Teilmengen, **Alles** übernimmt die ganze Menge). Vorgewählt ist **Zurück an den Ausgabeort**: Jeder Artikel geht an den Lagerort, aus dem er ausgegeben wurde. Ist keine Ausgabe gebucht (etwa bei Altbeständen), geht er an den Lagerort, an dem der Artikel am meisten liegt. Du kannst auch einen bestimmten Lagerort wählen. Alle Positionen werden in einer Buchung zurückgenommen; ist zu viel angegeben, wird nichts gebucht und der Grund genannt. Bestandsbewegungen wie Eingang, Ausgabe, Umlagerung und Aussonderung werden als Buchungen dokumentiert. Eine Aussonderung benötigt einen Grund und entsprechende Rechte.

**Artikel** beschreiben eure Ausstattung, **Kategorien** strukturieren sie und **Lagerorte** geben an, wo sie liegt. Prüfe den Tab Verlauf, wenn eine Bestandsänderung nachvollzogen werden soll. Weicht der Bestand von der Wirklichkeit ab, zählt ihr ihn mit einer [Inventur](stocktaking.md) nach; Korrekturen erscheinen im Verlauf als **Inventurkorrektur**.

### Welches Inventar du siehst

Über dem Inventar steht, welches Inventar gezeigt wird. Mit **Alle Abteilungen** im Abteilungswechsler oben siehst du das Material aller Abteilungen, für die du freigeschaltet bist. Wählst du eine Abteilung, zeigen Bestand, Artikel, Lagerorte und Verlauf nur ihr Material und das zentrale Material. Zuständig ist immer die Abteilung, der ein Artikel oder Lagerort gehört; in der Lagerortliste stehen zentrale und fremde Lagerorte mit einer Markierung (**Zentral**, Name der Besitzerabteilung, **Geteilt**).

### Mitglieder in mehreren Abteilungen

Jedes Mitglied hat genau einen persönlichen Lagerort. Gehört ein Mitglied mehreren Abteilungen an, nutzen alle diese Abteilungen denselben Lagerort: Jede Abteilung kann ihr eigenes Material darauf ausgeben und zurücknehmen und sieht dort nur ihr eigenes Material. Abteilungen, denen das Mitglied nicht angehört, sehen den Lagerort nicht.

### Lagerorte teilen

Jeder Lagerort gehört entweder **einer Abteilung** oder ist **zentral**. Beides legst du unter **Inventar → Lagerorte** im Feld **Abteilung** fest. Teilen sich mehrere Abteilungen einen Raum, etwa das Gerätehaus, gibt es zwei Wege:

- **Zentral:** Der Lagerort steht allen Abteilungen offen. Zentral anlegen oder einen Lagerort zentral machen kann nur, wer organisationsweit arbeitet.
- **Freigegeben für:** Der Lagerort gehört einer Abteilung. Unter **Freigegeben für** wählst du weitere Abteilungen aus.

Freigegebene Abteilungen dürfen dort ihr eigenes Material einlagern, umlagern, ausgeben und in der [Inventur](stocktaking.md) zählen. Den Lagerort selbst (Name, Struktur, Freigabe) ändert nur die besitzende Abteilung. In der Lagerortliste steht unter dem Namen, für wen ein Lagerort freigegeben ist.

Unterlagerorte gehören immer zur Abteilung ihres übergeordneten Lagerorts. Änderst du Abteilung oder Freigabe eines Lagerorts, übernehmen seine Unterlagerorte die Änderung. Ein neuer Unterlagerort startet mit der Freigabe des übergeordneten Lagerorts. Einen Lagerort an eine andere Abteilung abgeben kann nur, wer in beiden Abteilungen Lagerorte bearbeiten darf.

## Bestellungen verfolgen

Bestellungen sind in das Inventarmodul integriert über **Inventar → Bestellungen** erreichbar (auch über das Dashboard oder einen Direktlink). Je nach Aufgabe stehen eine reguläre Bestellung und eine Schnellbestellung zur Verfügung.

1. Erstelle die Bestellung mit den benötigten Positionen und Mengen.
2. Öffne die Detailansicht, um Positionen und ihren Status zu prüfen.
3. Wähle im Verlauf die zulässigen nächsten Status. Der Abschnitt **Statusverlauf** zeigt je Position, wer wann welchen Status gesetzt hat.
4. Bei inventarverknüpften Artikeln kannst du beim Eingang einen Lagerort für die Buchung auswählen und bei der Übergabe eine Ausleihe anlegen.

Welche Statuswechsel möglich sind, richtet sich nach der eingerichteten Bestellkonfiguration. Die Auswertung der Bestellungen bietet einen Überblick über den Beschaffungsprozess. Wenn Push auf eurem Server eingerichtet und auf deinem Gerät aktiviert ist, können neue Bestellungen und Statusänderungen eine Mitteilung auslösen.

## Eine fehlerhafte Buchung korrigieren

Ändere eine bestehende Bestandsbewegung nicht durch erneutes Buchen desselben Vorgangs. Prüfe im **Verlauf** Artikel, Menge und Lagerort und verwende mit entsprechender Berechtigung eine Gegenbuchung. Korrekturen bleiben dadurch nachvollziehbar. Bei unklarer Speicherrückmeldung zuerst Verlauf und Bestand prüfen, bevor du die Ausgabe erneut auslöst.
