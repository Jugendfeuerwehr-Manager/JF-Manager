# Mehrere Gruppen pro Mitglied (#76): Browserabnahme

Geprüft am 20.12.2026 mit `scripts/e2e/groups.cjs` gegen die isolierte Demo aus `backend/demo.py`: frische SQLite-Datenbank im Temp-Verzeichnis, eigener Django-Server, Vite-Testport, Chrome headless mit 1440 × 900 und 390 × 844 CSS-Pixeln. Nur fiktive Demodaten. Die Demo erlaubt in „Musterstadt-Mitte“ mehrere Gruppen, die anderen Abteilungen behalten eine Gruppe pro Mitglied. Stand: Commit `31b9ebf4`. Jeder Lauf ändert Demodaten, daher für jeden Lauf eine frische Demo starten.

| # | Ablauf | Konto | Ergebnis |
| --- | --- | --- | --- |
| E1 | Bestehende Zuordnungen nach Migration und Seed | Abteilungsjugendwart Mitte | bestanden: Regel „Mehrere Gruppen pro Mitglied erlaubt“, drei Mitglieder mit Chip „auch Leistungsgruppe“, Untertitel „26 Mitglieder · 3 Gruppen · 3 in mehreren Gruppen“ |
| E3 | Karte von „Gruppe 1“ nach „Gruppe 2“ ziehen | Abteilungsjugendwart Mitte | bestanden: Mitglied in beiden Gruppen (Board und API) |
| E4 | Shift + Ziehen nach „Leistungsgruppe“ | Abteilungsjugendwart Mitte | bestanden: „Gruppe 1, Leistungsgruppe“, Gruppe 2 verlassen |
| E5 | ✕ zweimal | Abteilungsjugendwart Mitte | bestanden: erst nur aus dieser Gruppe, danach ohne Gruppe und Karte unter „Ohne Gruppe“ |
| E6 | Kartenmenü per Tastatur (Fokus, Enter, Pfeiltasten, Enter) | Abteilungsjugendwart Mitte | bestanden: Häkchen für „Gruppe 1“, danach zusätzlich „Gruppe 2“ |
| E7 | Matrix | – | entfallen (Design-Feedback); Menü und Neuladen sind durch E6 und die API-Prüfung abgedeckt |
| E8 | Abteilung mit einer Gruppe: Ziehen, Menü, reines Hinzufügen über die API | Abteilungsjugendwart Nord | bestanden: Ziehen verschiebt, Menü wechselt wie Radio-Buttons, reines Hinzufügen HTTP 400 „nur eine Gruppe“ |
| E9 | Gruppe einer fremden Abteilung über die API | Systemadministration | bestanden: HTTP 400 „Gruppe gehört nicht zu den Abteilungen des Mitglieds“, auch mit Organisationsrechten |
| E10 | Serverfehler 500 beim Entfernen (abgefangene Route) | Abteilungsjugendwart Mitte | bestanden: Meldung „Nicht gespeichert“, Karte bleibt, Server unverändert |
| E11 | Mitglied bearbeiten: Mehrfachauswahl, alle Gruppen entfernen, speichern | Abteilungsjugendwart Mitte | bestanden: Feld „Gruppen“ als Mehrfachauswahl, leere Liste gespeichert |
| E16 | Mitte auf „Nur eine Gruppe“ | Systemadministration | bestanden: Dialog „… kann nicht umgestellt werden“, drei Mitglieder mit Gruppen und Link, Einstellung unverändert |
| E2 | Organisationsstandard umschalten, speichern, neu laden | Systemadministration | bestanden: „Gespeichert“, Wert bleibt nach Neuladen, Auswahl zeigt „Wie Organisation (mehrere)“; danach zurückgestellt |
| E18 | Betreuer ohne Gruppenrecht | Betreuer Nord | bestanden: `/groups` leitet um, Gruppenänderung HTTP 403, Einstellung HTTP 403 |
| E20 | Filter „Leistungsgruppe“ und Spalte in der Mitgliederliste | Abteilungsjugendwart Mitte | bestanden: 11 Treffer ohne Doppelte, Mitglieder mit zweiter Gruppe enthalten, Liste zeigt „Gruppe 1, Leistungsgruppe“ |
| E21 | Gruppenübersicht bei 390 px | Abteilungsjugendwart Mitte | bestanden: Dokumentbreite 390, Menüknopf 44 × 44 Pixel |

## Automatisiert statt im Browser

- **E12–E14 (Kern des Issues):** `participation/tests/test_multiple_groups.py`. Ein Kind in zwei Gruppen ist Zielmitglied der Übungen beider Gruppen, bei einer Übung für beide Gruppen nur einmal, wird nur einmal benachrichtigt, und die Regel „Gruppe ist eine von …“ greift über die zweite Gruppe.
- **E15:** Gruppenspalte der Dienstbuch-Anmeldungen kommagetrennt (`servicebook/api/registrations.py`, Backend-Suite).
- **E17:** Konfliktliste ohne `view_member` zeigt nur die Anzahl (`members/test_group_policies.py`).
- **E19:** Portal zeigt die Gruppen freigegebener Abteilungen (`portal/tests/test_policy.py`, `PortalDataView.spec.ts`).
- **E22:** Der Delta-Endpunkt ändert nur die genannten Gruppen und sperrt die Mitgliedszeile; veraltete Version der Einstellung ergibt 409 `stale` (`members/test_groups.py`, `members/test_group_policies.py`). Zwei gleichzeitige Browser wurden nicht getestet.
- Gruppenansicht nur lesend (Gruppenrecht ohne `members.change_member`): `GroupManagementView.spec.ts`. Die Demo hat kein solches Konto.

## Grenzen

- Kein echtes Touch-Gerät. HTML5-Ziehen wurde über Drag-Events ausgelöst; auf Touch ist das Kartenmenü der vorgesehene Weg.
- Lokal nur SQLite. Backend- und Frontend-Suiten liefen vollständig lokal; PostgreSQL prüft die CI.
- Das PrimeVue-Popup schließt bei Fensterereignissen (etwa einem Screenshot). Das Skript öffnet es danach neu. Bei normaler Bedienung tritt das nicht auf.
