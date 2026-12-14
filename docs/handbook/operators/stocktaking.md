# Inventur

Mit einer Inventur gleicht ihr den Bestand im System mit dem ab, was wirklich im Schrank liegt. Gezählt wird am Smartphone direkt vor dem Regal oder am PC mit Tastatur. Mehrere Personen können gleichzeitig zählen. Gebucht wird erst ganz am Ende und nur von der Inventarverwaltung.

| Wer | Was | Recht |
| --- | --- | --- |
| Inventurhelfer | Zählen, Lagerort oder Artikel abschließen, nachzählen | **Inventur zählen** (Rolle „Inventurhelfer (Abteilung)“) |
| Inventarverwaltung | Inventur starten, prüfen, Abweichungen klären, buchen, abbrechen | **Inventur anlegen, prüfen und buchen** sowie Buchungsrechte im Inventar |

Inventurhelfer sehen bei einer Blindzählung das Soll erst, wenn ein Lagerort oder Artikel abgeschlossen ist. Sie können nichts buchen und sehen das übrige Inventar nicht. So können auch Jugendliche oder Eltern beim Zählen helfen. Rollen vergibt die Administration unter [Rollen und Delegation](../administrators/roles.md).

## Bestand hängt am Lagerort

Im JF-Manager liegt Bestand immer an einem **Lagerort**, zum Beispiel „Kleiderkammer“ oder „Schrank 2, Fach 3“. Gezählt wird deshalb immer pro Lagerort. Habt ihr nur einen Lagerort, wählt die Anwendung ihn automatisch und es gibt keine Ortsauswahl. Fächer müssen nicht beschriftet sein.

Eine Abteilung zählt ihr Material an diesen Lagerorten:

- an **eigenen Lagerorten**,
- an **zentralen Lagerorten** (ohne Abteilung, in der Liste mit „G“ markiert),
- an Lagerorten, die eine andere Abteilung für sie **freigegeben** hat, zum Beispiel ein gemeinsames Gerätehaus. Wie das geht, steht unter [Lagerorte teilen](inventory.md#lagerorte-teilen).

An zentralen und freigegebenen Lagerorten zählt jede Abteilung nur ihr eigenes Material. Material anderer Abteilungen erscheint in der Zählung nicht und bleibt beim Buchen unverändert. Zwei Abteilungen können denselben Lagerort also gleichzeitig zählen.

**Persönliche Lagerorte** von Mitgliedern (ausgegebene Kleidung) werden nie gezählt. Was ein Mitglied hat, steht unter **Inventar → Ausgegeben** und im Mitgliederprofil.

## Inventur starten

1. Öffne **Inventur** im Bereich Material und wähle **Inventur starten**.
2. Gib einen Titel ein, z. B. „Herbstinventur Kleiderkammer“, und wähle die Abteilung.
3. Zähle **alle Lagerorte** der Abteilung (eigene, zentrale und freigegebene) oder wähle einzelne aus. Untergeordnete Lagerorte zählen mit.
4. Lass **Blindzählung** eingeschaltet. Dann sieht beim Zählen niemand, wie viel laut System da sein müsste. Das verhindert, dass Zahlen unbewusst übernommen werden.
5. **Starten**. Je Abteilung kann immer nur eine Inventur offen sein.

![Liste der Inventuren mit einer laufenden Inventur](../images/stocktaking-list.png)

*Die laufende Inventur ist für alle mit Zählrecht in der Abteilung sichtbar.*

Ab dem Start dürfen Ausgabe, Rücknahme und Eingang weiterlaufen. Buchungen während der Inventur rechnet die Anwendung beim Buchen heraus. Trotzdem am besten zählen, wenn gerade nichts ausgegeben wird.

## Am Smartphone zählen

Öffne die Inventur. Du entscheidest, wie du vorgehst:

- **Nach Ort:** Du stehst vor einem Schrank und zählst alles, was darin liegt.
- **Nach Artikel:** Du zählst einen Artikel, etwa alle T-Shirts, über alle Lagerorte.

![Übersicht einer Inventur am Smartphone mit Fortschritt, Vorschlag für den nächsten Lagerort und Lagerortliste](../images/stocktaking-overview.png)

*Oben steht der Fortschritt, darunter der Vorschlag „Als Nächstes zählen“. Mit **Übernehmen** zeigst du anderen, dass du diesen Lagerort zählst.*

Auf dem Zählbildschirm siehst du die Artikel des Lagerorts. Jede Größe ist eine Kachel:

- **Auf die Kachel tippen** zählt eins dazu. Das ist der schnellste Weg, wenn du Teil für Teil in die Hand nimmst.
- **−** nimmt einen Zähler zurück, wenn du dich vertippt hast.
- **Menge eingeben** öffnet den Zahlenblock für Stapel. **Setzen** ersetzt den Wert, **dazu +** addiert einen weiteren Stapel.
- Über das Suchfeld oben findest du Artikel, die nicht in der Liste stehen, etwa ein falsch einsortiertes Teil.

![Zählbildschirm eines Lagerorts: Größen als Kacheln mit Plus und Minus](../images/stocktaking-area.png)

*Gezählte Größen werden grün. Unten steht der letzte Schritt, falls du ihn prüfen willst.*

![Zahlenblock zum Setzen einer Stapelmenge](../images/stocktaking-pad.png)

*Mit dem Zahlenblock trägst du einen ganzen Stapel auf einmal ein.*

Jeder Schritt wird sofort gespeichert. **Ohne Netz** im Keller bleiben die Zählschritte auf dem Gerät und werden übertragen, sobald wieder Verbindung besteht. Der Kopf zeigt dann, wie viele Schritte noch warten. Die Seite selbst muss einmal mit Verbindung geöffnet worden sein.

### Lagerort abschließen

Hast du alles gezählt, tippe auf **Fertig**. Erst jetzt deckt die Anwendung das Soll auf:

- Was du nicht gezählt hast, zählt als **0**.
- Bei jeder Abweichung entscheidest du: **Nachzählen**, solange du noch vor dem Regal stehst, oder **Stimmt so**.

![Abschluss eines Lagerorts: 13 Positionen stimmen, 5 weichen ab](../images/stocktaking-finish.png)

*Ein Minus heißt, es liegt weniger da als im System steht; ein Plus heißt, es liegt mehr da.*

Fehlt noch etwas, lässt sich ein abgeschlossener Lagerort wieder öffnen, solange die Inventur nicht gebucht ist.

### Scannen

**Etikett oder Artikel scannen** öffnet die Kamera. Ein Lagerort-Etikett führt direkt zum Zählen dieses Ortes. Ein Artikelcode (Barcode, Inventarnummer) zählt eins dazu, oder du wählst **Scan, dann Menge**. Die Kamera funktioniert in allen aktuellen Browsern, auch in Safari auf iPhone und iPad. Ohne Kamera tippst du den Code ein oder nutzt einen Handscanner.

Etiketten mit QR-Code und Zähllisten für Papier druckst du unter **Drucken** in der Inventur.

![Druckansicht mit QR-Etiketten für drei Lagerorte](../images/stocktaking-labels.png)

*Ein Etikett ans Regal kleben genügt; Fächer müssen nicht einzeln beschriftet sein.*

## Am PC zählen (Zählplatz)

Am PC (großer Bildschirm mit Maus) öffnet die Inventur-Übersicht den Zählplatz direkt über **Zählplatz öffnen**; auf Smartphone und Tablet führt sie in die Zählung nach Lagerort oder Artikel. Du musst die Ansicht nicht selbst wählen.

Der **Zählplatz** eignet sich, wenn jemand vorliest und eine zweite Person tippt, oder für Papierlisten, die nachträglich eingegeben werden.

| Taste | Wirkung |
| --- | --- |
| Zahl, dann **Enter** | Menge setzen und zur nächsten Zeile springen |
| **↑** / **↓** | Zeile wechseln |
| **+** / **−** | eins mehr oder weniger |
| **Strg** + **Enter** | Lagerort abschließen |

Ein Handscanner im Suchfeld springt direkt zur passenden Zeile und zählt eins dazu. Rechts siehst du, wo als Nächstes gezählt werden sollte, was am Lagerort noch offen ist und wer gerade live mitzählt.

![Zählplatz am PC mit Lagerortliste, Zähltabelle und Hinweisen](../images/stocktaking-desk.png)

*Bei Blindzählung steht in der Spalte Soll „verdeckt“.*

## Prüfen und buchen

Diese Schritte erledigt die Inventarverwaltung unter **Prüfen & buchen**.

1. Oben siehst du, wie viel gezählt ist, wie viele Positionen stimmen und wie groß Fehl- und Mehrmenge sind.
2. Jede Abweichung braucht einen **Grund**:

    | Grund | Wann | Was gebucht wird |
    | --- | --- | --- |
    | **Aussortieren** | Teil ist verloren, beschädigt, verschlissen oder gestohlen | Aussonderung mit Grund |
    | **Ausgabe an Mitglied nachbuchen** | Teil wurde ausgegeben, aber nie gebucht | Ausgabe an das gewählte Mitglied |
    | **Umlagerung** | Teil liegt an einem anderen Lagerort | Umlagerung zwischen den Lagerorten |
    | **Inventurdifferenz** | Ursache unbekannt | Inventurkorrektur |

    Liegt ein Teil an einem Ort zu viel und am anderen zu wenig, schlägt die Anwendung die Umlagerung selbst vor. Gab es beim selben Artikel schon in früheren Inventuren Abweichungen, steht ein Hinweis dabei.

3. Bist du unsicher, wähle **Nachzählen anfordern**. Die Position erscheint dann wieder bei den Zählenden.
4. Sind alle Positionen gezählt und alle Abweichungen geklärt, wird **… Korrekturen buchen** aktiv. Was noch fehlt, steht darüber.

![Prüfansicht mit Kennzahlen und Abweichungen, je Position Grund und Notiz](../images/stocktaking-review.png)

*Filter: **Offen** zeigt, was noch einen Grund braucht; **Alle Positionen** zeigt auch, was stimmt.*

Beim Buchen entstehen echte Buchungen (Aussonderung, Ausgabe, Umlagerung) und für den Rest die Buchungsart **Inventurkorrektur**. Danach entspricht der Bestand dem Gezählten, und die Inventur ist abgeschlossen und nur noch lesbar. Alle Buchungen stehen mit Verweis auf die Inventur im Verlauf und lassen sich wie jede Buchung mit einer [Gegenbuchung](inventory.md#eine-fehlerhafte-buchung-korrigieren) korrigieren.

**Inventur abbrechen** beendet eine Inventur ohne Buchung. Die Zählungen bleiben lesbar, am Bestand ändert sich nichts.

**Inventur löschen** (unter **Leitung** in der Übersicht) entfernt eine nicht gebuchte Inventur samt ihrer Zählungen, etwa wenn sie versehentlich oder zum Ausprobieren angelegt wurde. Das dürfen nur Administratoren (Recht „Inventur löschen“); der Bestand ändert sich nicht. Gebuchte Inventuren bleiben als Nachweis ihrer Korrekturen erhalten.
