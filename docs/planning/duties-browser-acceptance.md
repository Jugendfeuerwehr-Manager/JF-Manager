# Rückmeldungen, Erinnerungen und Kalender-Abo (#57): Browserabnahme

Geprüft am 23.12.2026 mit `scripts/e2e/duties.cjs` gegen die isolierte Demo aus `backend/demo.py`: frische SQLite-Datenbank im Temp-Verzeichnis, eigener Django-Server, Vite-Testport, Chrome headless mit 1440 × 900 und 390 × 844 CSS-Pixeln. Der Abschlusslauf lief gegen den Produktions-Build mit der Content-Security-Policy aus `frontend/nginx.conf`. Nur fiktive Demodaten. Jeder Lauf ändert Demodaten, daher für jeden Lauf eine frische Demo starten.

| # | Ablauf | Konto | Ergebnis |
| --- | --- | --- | --- |
| D1 | Einstellungen → Dienste: Grund bei Absagen verlangen, zweiten Erinnerungszeitpunkt ergänzen, Personenkreis „Atemschutz“ anlegen | Abteilungsjugendwart Mitte | bestanden, ohne Recht auf die übrigen Einstellungen |
| D2 | Entwurf mit Personenkreis veröffentlichen | Ausbildungsplanung | bestanden: genau die zwei Personen des Kreises gefragt |
| D3 | Handy: Karte auf der Übersicht, Einladung im Eingang öffnet den Dienst | Jugendleiter Mitte | bestanden |
| D4 | Handy: Absage ohne Grund abgelehnt, mit Grund gespeichert | Jugendleiter Mitte | bestanden |
| D5 | Zahlen und Grund bei den Meldungen; unter „Meine Dienste“ kein Grund anderer | Ausbildungsplanung, Abteilungsjugendwart | bestanden |
| D6 | Erinnerung zum fälligen Zeitpunkt, zweiter Lauf eine Minute später | – (Worker-Funktion mit fester Uhr) | bestanden: nur die offene Person, nur einmal |
| D7 | Zusage am Desktop | Abteilungsjugendwart Mitte | bestanden: 1 zugesagt, 1 abgesagt |
| D8 | Dienst für ausgewählte Personen in Nord | Betreuer Nord, Abteilungsjugendwart Nord | bestanden: für den Betreuer 404 in der API (Gegenprobe mit normalem Dienst: 200) und kein Titel in Kalender, Dienstbuch, Übersicht, Eingang und „Meine Dienste“; Ausgewählte sehen das Abzeichen |
| D9 | Kalender-Abo vor der Freigabe | Jugendleiter Mitte, Systemadministration | bestanden: ausgeschaltet und Anlegen abgelehnt, danach freigeschaltet |
| D10 | Abo mit älterer Anmeldung anlegen | Jugendleiter Mitte | bestanden: Passwort erneut verlangt; Adresse nach Neuladen weder auf der Seite noch in API oder Browserspeicher |
| D11 | Abruf ohne Cookies | – | bestanden: nur eigene Dienste mit `(-)`, keine Namen und Gründe, kein Cookie, nicht zwischenspeicherbar; POST 405; das Geheimnis öffnet keine andere API |
| D12 | Widerrufen | Jugendleiter Mitte | bestanden: sofort 404 mit derselben Antwort wie bei einer unbekannten Adresse |
| D13 | Übersicht, „Meine Dienste“, Dienst, Profil und Übungsplan bei 1440 und 390 px, hell und dunkel | Jugendleiter Mitte | bestanden: kein waagerechtes Scrollen |
| D14 | JavaScript-Fehler | alle | bestanden: keine |

## Dabei gefunden und behoben

- Abteilungsjugendwarte und Ausbildungsplanung durften die Standards ihrer Abteilung ändern, erreichten die Seite **Einstellungen → Dienste** aber nicht.
- Einladungen und Erinnerungen fehlten im Eingang, sobald eine Abteilung ausgewählt war.

## Automatisiert statt im Browser

- Rechte je Endpunkt (anonym, fehlendes Recht, fremde Abteilung, Portalkonto, berechtigt): `participation/tests/test_duty_api.py`, `test_staff_api.py`, `test_calendar_feed.py`.
- Nachtruhe, Zeitumstellung, Verschiebung und Ausfall des Workers: `notifications/tests_duties.py`.
- Ablauf, Drosselung, deaktiviertes Konto und maskierte Protokolle des Kalender-Abos: `participation/tests/test_calendar_feed.py`.

## Grenzen

- Keine echte Push-Zustellung auf iPhone und Android und kein Abo in Apple, Google oder Outlook. Beides braucht eine öffentlich erreichbare Installation.
