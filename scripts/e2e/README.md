# Browser-Regressionstests (E2E)

`regressions.cjs` prüft im echten Browser Abläufe, die schon einmal kaputt waren:

| Szenario | Ablauf |
| --- | --- |
| `parent` | Elternteil einladen, Zugang im Browser einrichten, Elternteil löschen, mit derselben E-Mail-Adresse neu anlegen, erneut einladen und registrieren, im Portal anmelden. |
| `servicebook` | Vergangener Dienst mit Ausbildungstermin; ein Mitglied ist zugleich im Team. Nach der Erfassung im Team ist die Teilnehmerzeile gesperrt und der Dienst verschwindet aus „Anwesenheit offen“. |
| `forms` | Am Handy (Touch, native `confirm()` wird abgelehnt) mit einer Abteilungsrolle: Organisationsformular ist nur lesbar, Liste nennt den Abteilungs-Switcher, Abschnitt entfernen über den eigenen Dialog, unbenutztes Formular löschen, Formular mit Antrag bleibt und verweist auf „Aktiv“ (#44). |
| `meetings` | Als Abteilungsjugendwart (Standardvorlage): leere Sitzung bearbeiten; bei einer Sitzung mit Beschlüssen sind Abteilung, Datum und Protokoll gesperrt, die Notiz bleibt änderbar; Sitzung mit übernommenem Antrag lässt sich nicht löschen; Sitzung nach Hinweis löschen, Beschlüsse werden aufgehoben, Anträge sind wieder offen und die Siegelkette bleibt gültig (#52). |
| `feedback` | Am Handy als Abteilungsjugendwart (Standardvorlage plus Einzelrecht „Eintrag löschen“): an der Anwesenheit eines Dienstes eine Rückmeldung schreiben; E-Mail und Benachrichtigung an das Elternteil ohne Text, Text nur verschlüsselt gespeichert; Elternteil liest sie im Portal über den Link aus der Mail; im Profil ist der Text verborgen und wird nach Bestätigung (Passwort, Code) eingeblendet und protokolliert; Bearbeiten ohne neue Nachricht, Eltern sehen „bearbeitet“; Löschen leert das Portal (#58). |
| `removal` | Als Abteilungsjugendwart: beschlossenen Antrag nach Hinweis löschen (Sitzung bleibt ohne Beschluss); übernommenen Antrag mit Warnung löschen (Mitglied bleibt); zentraler Textbaustein nur lesbar; Textbaustein anlegen, bearbeiten, löschen; verwendeten Baustein löschen, der Formularentwurf behält den Text. |

Das Skript läuft **nur gegen die isolierte Demo** aus `backend/demo.py` (prüft Demo-Verzeichnis, Einstellungen und `localhost`). Es legt bei jedem Lauf eigene Datensätze an; wiederholte Läufe sind möglich. Einladungsmails bleiben im Speicher der Demo, daher erzeugt das Skript den Link der offenen Einladung über `manage.py shell`; die Einladung selbst läuft über die echte API.

## Ausführen

```bash
# 1. Demo starten (Ausgabe nennt das Demo-Verzeichnis)
cd backend && PIPENV_DONT_LOAD_ENV=1 pipenv run python demo.py --port 8021

# 2. Frontend gegen die Demo
cd frontend && VITE_BACKEND_URL=http://127.0.0.1:8021 npx vite --port 5184

# 3. Playwright (nur playwright-core, Systemchrome)
npm install --prefix /tmp/jf-e2e --no-save playwright-core@1.56.1

# 4. Lauf aus dem Repository-Wurzelverzeichnis
JF_E2E_DEMO_DIR=/pfad/zu/jf-manager-demo-xxxx \
JF_E2E_URL=http://localhost:5184 \
JF_DEMO_PYTHON="$(cd backend && pipenv --venv)/bin/python" \
PLAYWRIGHT_MODULE=/tmp/jf-e2e/node_modules/playwright-core \
CHROME_PATH="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
node scripts/e2e/regressions.cjs
```

`JF_E2E_SCENARIOS=parent`, `=servicebook`, `=forms`, `=meetings`, `=removal` oder `=feedback` beschränkt den Lauf. Der Anmeldecode der Demo gilt nur einmal; lehnt die Demo ihn ab, wartet das Skript auf das nächste 30-Sekunden-Fenster.
