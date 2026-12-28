# Globale Suche

Die globale Suche findet Datensätze aller angebundenen Module, dazu Seiten und Aktionen. Sie läuft in der vorhandenen PostgreSQL-Datenbank. Es gibt keinen Suchdienst, keinen zweiten Datenbestand und keine eigene Tabelle.

**Grundsatz:** Ein Feld ist nur durchsuchbar, wenn dieselbe Person es beim selben Datensatz auch sehen darf.

## Weg einer Anfrage

1. `POST /api/v1/search/` mit Suchtext, Modul der aktuellen Seite und aktiver Abteilung (`search/api/viewsets/search.py`).
2. `SearchAccess` (`search/access.py`) fragt je Datentyp das ViewSet des Moduls nach den sichtbaren Datensätzen. Modulrecht, Abteilungen und Sonderregeln kommen damit aus derselben Stelle wie in der Liste des Moduls.
3. `_Matcher` (`search/services/search.py`) lässt Felder weg, für die das Recht fehlt. Gilt ein Recht nur in einzelnen Abteilungen, zählt das Feld nur bei deren Datensätzen.
4. Erst dann wird verglichen, sortiert und begrenzt. Alles steht in einer Datenbankabfrage, es wird nichts nachträglich aussortiert.

Die Aufrufe lesen nur. Sie nutzen trotzdem POST, damit Namen nicht in Adressen, Zugriffsprotokollen und im Browserverlauf stehen. Deshalb gilt eine eigene Rechteklasse (`SearchPermission`): `DepartmentRoleModelPermissions` würde POST als „Anlegen“ deuten.

| Aufruf | Zweck |
| --- | --- |
| `POST /api/v1/search/` | Treffer in Gruppen und Treffer in anderen Abteilungen |
| `POST /api/v1/search/preview/` | Angaben und Aktionen zu einem Datensatz, sonst 404 |
| `POST /api/v1/search/code/` | sichtbare Datensätze mit genau diesem Code |
| `POST /api/v1/search/recent/` | aktuelle Titel zu gemerkten Datensätzen |

## Abteilungen

Gesucht wird in der aktiven Abteilung. Treffer aus anderen Abteilungen stehen getrennt unter „In anderen Abteilungen“, sofern das Recht für das Modul dort gilt. Fehlt es, gibt es keinen Hinweis, auch nicht über „Weitere vorhanden“.

`open_in` nennt die Abteilung, in die das Frontend vor dem Öffnen wechselt. Ohne den Wechsel würde die Detailseite mit 404 antworten, weil sie die aktive Abteilung mitschickt. Der Wechsel wird mit einer Meldung angezeigt. Namen von Abteilungen ohne Leserecht nennt die Suche nicht.

## Codes scannen

Kamera und Handscanner nutzen denselben Aufruf. Er vergleicht nur Felder mit `code=True` und nur ganze Codes, mit denselben Rechten wie die Suche. Genau ein Datensatz öffnet sich sofort. Bei keinem oder mehreren zeigt das Suchfenster den Code als Suchtext.

- **Kamera:** `SearchScanner.vue` nutzt `useBarcodeScanner`, wie die Inventur. Das Bild verlässt das Gerät nicht.
- **Handscanner:** `useScannerKeys` erkennt Zeichenfolgen mit höchstens 60 ms Abstand, die mit Enter oder Tab enden. Ein einzelnes Gerät öffnet „Stück finden“, weil dort Prüfen und Ausgeben bereitliegen. In Eingabefeldern, bei offenen Dialogen und in der Inventur bleibt er aus. Auf Seiten mit Formularen (`INPUT_PAGES` in `GlobalSearch.vue`) erscheint der Treffer im Suchfenster, damit keine Eingaben verloren gehen. Neue Formularseiten dort ergänzen.

## Reihenfolge

1. Genau passender Code (Inventarnummer, Barcode, Artikelnummer, Ausweisnummer)
2. Modul der aktuellen Seite
3. Wortanfang im Titel, dann Teilwort im Titel, dann andere Felder, zuletzt ähnlich klingende Namen

`search/text.py` vergleicht Suchtext und Daten in gleicher Schreibweise: klein, ä = ae, ö = oe, ü = ue, ß = ss. Das Frontend nutzt dieselben Regeln für die Markierung (`frontend/src/utils/searchText.ts`). Ein oder zwei Zeichen treffen nur Wortanfänge.

Bei gleich guten Treffern gilt `ordering()` des Suchanbieters. Dienste und Ausbildungen zeigen den nächsten Termin zuerst (`nearest_first`), Bestellungen und Qualifikationen die neuesten.

### Ähnlich klingende Namen

„Meier“ findet auch Maier, Mayer und Mayr. `sound` (`search/text.py`) ersetzt dafür in Suchwort und Namen verwechselbare Schreibweisen: ei/ai/ey/ay, th/t, d/t, ph/v/f, c/ch/k, Dehnungs-h, Doppelbuchstaben und einige mehr. `Sounding` ist dieselbe Regel in SQL, die Liste `_SOUNDS` gilt für beide.

- Das gilt nur für Felder mit `person=True` und Wörter ab vier Buchstaben.
- Verglichen wird ab dem Wortanfang.
- Diese Treffer stehen hinter denen in der eingegebenen Schreibweise.
- Rechte und Abteilungen wirken wie bei jedem anderen Vergleich. Es gibt keine gespeicherte Lautschrift, nur einen weiteren Index.
- Unter SQLite übernimmt eine Python-Funktion den SQL-Ausdruck, weil er dort zu tief verschachtelt ist.

Wer `_SOUNDS` ändert, muss die Indizes `search_…_sound` löschen. Das nächste `migrate` legt sie neu an. Mit einem alten Index bleiben die Treffer richtig, die Suche wird nur langsamer.

### Tippfehler

Tippfehler werden erst berücksichtigt, wenn sonst nichts passt, und nur in Titelfeldern. Verglichen wird die Ähnlichkeit der Buchstabengruppen, dazu jede Vertauschung zweier Nachbarbuchstaben („Fishcer“). Das braucht die PostgreSQL-Erweiterung `pg_trgm`. `test_list_of_real_typing_errors` enthält eine Liste typischer Vertipper; neue Beispiele aus der Praxis dort ergänzen.

## Index

`search/indexes.py` legt nach jedem `migrate` die Erweiterung `pg_trgm` und je Suchfeld einen Trigramm-Index an, für Personennamen einen zweiten für den Klang. Die Liste ergibt sich aus den Suchanbietern, deshalb braucht ein neues Feld keine Migration. Darf der Datenbankbenutzer die Erweiterung nicht anlegen, steht eine Warnung im Protokoll. Die Suche arbeitet dann mit Teilwörtern und ohne Tippfehlertoleranz weiter, ebenso unter SQLite.

`jfctl`-Sicherungen enthalten Erweiterung und Indizes.

Felder mit `prefix` (Gerätenummer mit Gruppenkürzel, `GAS-0004`) verbinden zwei Tabellen und haben deshalb keinen eigenen Index. Bei Installationen mit sehr vielen Geräten ist das die erste Stelle, an der man messen sollte.

## Abschaltbare Module

Ein ausgeschaltetes Modul sperrt die Middleware über die Adresse. Die Suche hat eine eigene Adresse, deshalb nennt der Suchanbieter das Modul in `optional_module` (Schlüssel aus `settings_manager/modules.py`). Ist es aus, gibt es den Datentyp für die Suche nicht: keine Treffer, kein Code, keine Vorschau und kein Eintrag unter „Zuletzt geöffnet“.

| Modul | Durchsuchbar | Nicht durchsuchbar |
| --- | --- | --- |
| Einsätze | Stichwort, Art, Nummer, Objekt, Straße, Ort | Berichte, Tagebuch, Bemerkungen, Namen der Kräfte |
| Einweisungen | Titel, Nummer, Art, Ort, Thema | Protokoll, Teilnehmende |
| Geräte & PSA | Bezeichnung, Nummern und Codes, Kennzeichen, Modell, Hersteller; Sets; Werkstätten | Bemerkungen, Tank-PIN, ausgesonderte Stücke (diese kennt „Stück finden“) |
| Adressbuch | Firma, Namen, Ansprechpersonen, Nummer, Ort, geschäftliche Kontaktdaten | Bankdaten, private Nummern, Bemerkungen, archivierte Adressen |
| Unfallmeldungen | nichts | alles: verschlüsselte Gesundheitsangaben, und jeder Abruf wird protokolliert |
| Einsatzbereitschaft, Ehrungen | nichts: Auswertungen ohne eigene Datensätze | |

Einsätze, Einweisungen und Geräte zeigen in ihrer Liste alle erlaubten Abteilungen, unabhängig von der aktiven. Die Suche übernimmt das, ihre Treffer stehen also nie unter „In anderen Abteilungen“. Das Adressbuch gehört der ganzen Organisation und braucht ein organisationsweites Recht.

## Neuen Datentyp aufnehmen

1. `<app>/search.py` mit einem Suchanbieter anlegen. Die Datei wird automatisch geladen.

   ```python
   @register
   class OrderSearch(SearchProvider):
       kind = "order"
       module = "orders"
       label = "Bestellungen"
       icon = "pi pi-shopping-cart"
       viewset = OrderViewSet              # Modulrecht und sichtbare Datensätze
       department_path = "department"      # Weg vom Datensatz zur Abteilung
       fields = (
           SearchField("member__lastname", person=True),  # findet auch ähnlich klingende Namen
           SearchField("notes"),
           SearchField("items__item__name", many=True),
       )

       def ordering(self): ...                     # Reihenfolge gleich guter Treffer
       def with_related(self, queryset): ...       # verknüpfte Daten in einem Zug laden
       def title(self, order): ...
       def subtitle(self, order, access): ...
       def target(self, order): ...                # Seite, die den Datensatz öffnet
       def facts(self, order, access): ...         # Angaben der Vorschau
       def actions(self, order, access): ...       # nur erlaubte Schritte
   ```

2. In `search/tests/samples.py` einen Beispieldatensatz mit einem eindeutigen Wort in jedem Textfeld ergänzen und in `test_superuser_finds_exactly_the_declared_fields` die durchsuchbaren Felder nennen. Ohne Beispiel schlägt der Test fehl.
3. Gehört der Datentyp zu einem neuen Modul, dessen Pfad in `frontend/src/composables/useSearchShortcuts.ts` eintragen. Mehr ist im Frontend nicht nötig: Symbol, Bezeichnung, Ziel und Aktionen liefert der Server.

Regeln für Suchanbieter:

- Braucht ein Feld in der Detailansicht ein eigenes Recht, bekommt es dasselbe `right`. Titelfelder dürfen keines brauchen.
- Verknüpfte Datensätze mit eigenen Rechten nicht durchsuchen und nur nennen, wenn sie sichtbar sind (`access.visible_ids`). Beispiel: Kinder eines Elternteils aus einer anderen Abteilung. Ausnahme: Die Detailansicht nennt sie jedem, der den Datensatz sieht, etwa das Mitglied einer Bestellung. Solche Felder bekommen kein `title=True`, damit das Mitglied selbst zuerst kommt.
- Freitexte, in denen Angaben zur Gesundheit oder zu Vorfällen stehen können, nicht durchsuchen: besondere Vorkommnisse, Notizen zu Personen, Antworten in Aufnahmeanträgen, Beschreibungen von Anhängen.
- Gesundheitsangaben, verschlüsselte Texte und das Geburtsdatum gehören weder in die Suche noch in die Vorschau. Die Vorschau zeigt das Alter.
- Aktionen führen auf vorhandene Seiten oder Dialoge. Die Suche selbst ändert nichts.

Sonderfälle, die ein Suchanbieter überschreiben kann:

| Methode | Wofür | Beispiel |
| --- | --- | --- |
| `available(access)` | Datentyp ohne eigenes Leserecht | Anhänge: sobald ein Bereich mit Anhängen sichtbar ist |
| `right_for(record)` | Leserecht hängt vom Datensatz ab | Anhänge: Recht des Datensatzes, an dem sie hängen |
| `narrow(queryset, access)` | sichtbare Datensätze, die sich aus der Suche nicht öffnen lassen | Qualifikationen des eigenen Kontos ohne Organisationsblick |
| `view_right`, `model` | ViewSet ohne Modellrecht oder ohne `queryset` | Bibliothek: sichtbar mit dem Recht für das Modul Ausbildung |

Kann ein Modul abgeschaltet werden, gehört sein Schlüssel in `optional_module`.

Hat ein Datentyp keine eigene Seite je Eintrag, führt das Ziel auf die Liste mit der ID im Parameter (`/groups?group=5`). `useLinkedEntry` scrollt dorthin und markiert den Eintrag. Öffnet die Seite den Eintrag in einem Fenster oder daneben, übernimmt `useLinkedRecord` einen Treffer auch dann, wenn die Seite schon offen ist.

Anhänge an Übungsvorlagen fehlen, weil Vorlagen keine eigene Seite haben.

## Rechtetest

`search/tests/test_rights.py` sucht nach jedem Wort aus jedem Textfeld, für jede Rollenvorlage sowie ohne Recht, mit reinem Organisationsblick und mit gemischten Rollen in zwei Abteilungen. Ein Treffer ist nur erlaubt, wenn die normale Detailansicht dieses Wort derselben Person zeigt. Rollenvorlagen mit gleichen Rechten auf durchsuchbare Daten laufen einmal.

## Demodaten

`seed_demo` legt zu jedem Datentyp der Suche mindestens einen Eintrag an, `test_every_kind_of_the_search_has_something_to_find` prüft das. Zum Ausprobieren:

| Suche | Zeigt |
| --- | --- |
| „Meier“ | ähnlich klingende Namen (Aufnahmeanträge von Lukas Meier und Emma Maier) |
| „MITTE-HELM-01“ oder der Barcode des Helms | direkter Treffer über einen Code |
| „Zeltlager“ | Treffer aus mehreren Bereichen |
| „GAS-101“ | Gerät über die Nummer am Etikett (nur mit `--feuerwehr`) |
| „Motorsäge“ | Geräte und eine Einweisung (nur mit `--feuerwehr`) |

## Datenschutz im Browser

- Suchtexte werden weder am Server noch im Browser gespeichert.
- „Zuletzt geöffnet“ merkt sich Typ und ID bis zum Ende der Browsersitzung oder bis zum Abmelden. Titel liefert der Server nach neuer Rechteprüfung.
- Treffer und Vorschauen werden beim Schließen des Fensters verworfen.
- Je Konto sind 240 Anfragen pro Minute möglich, ein Suchtext hat höchstens 100 Zeichen.

## Grenzen

QR-Codes von Lagerorten (`jf-lagerort:…`) kennt nur die Inventur.

Ein eigener Suchdienst lohnt sich erst, wenn eine Installation trotz Index dauerhaft über 300 ms braucht oder der Inhalt von PDF-Dateien durchsucht werden soll. Die Suchanbieter blieben dann bestehen.
