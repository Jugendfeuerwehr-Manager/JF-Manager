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
| `attachments` | Übungsanhänge (#75) für **Betreuer** (Standardvorlage plus „Übungsanhänge“ lesen, wie im Issue), **Jugendleiter** und **Abteilungsjugendwart**: Handout einer freigegebenen Übung öffnen, PDF-Anhang in der Vorschau der App zeichnen lassen, über „Herunterladen“ speichern und bytegleich prüfen; alle Dateiadressen der API (`file_url`, Download-Endpunkt, Übungsbild) liefern die Datei, `file_url` zeigt auf den Ursprung der App. Laden und Zeichnen eines ~4-MB-PDFs muss im Zeitbudget bleiben. Gegenproben: ohne Anmeldung, mit einer Rolle ohne Übungsrecht und für die Übung einer fremden Abteilung liefert derselbe gültige Link keine Datei. |

`groups.cjs` ist die Browserabnahme für mehrere Gruppen pro Mitglied (#76): Board (Ziehen, Shift, ✕, Tastaturmenü, Rücknahme bei Serverfehler), Mitgliederformular, Abteilung mit einer Gruppe, Abteilungsgrenze, Betreuer ohne Gruppenrecht, Einstellung mit Konfliktdialog und 390 px. Es legt die Handbuchbilder in `JF_E2E_SHOTS` ab (Standard: `$TMPDIR/jf-e2e-groups`) und braucht für jeden Lauf eine frische Demo. Ergebnis: `docs/planning/groups-browser-acceptance.md`. Aufruf wie unten, nur mit `node scripts/e2e/groups.cjs`.

`duties.cjs` ist die Browserabnahme für Rückmeldungen der Betreuenden, Erinnerungen, verborgene Dienste und das Kalender-Abo (#57). Bilder landen in `JF_E2E_SHOTS` (Standard: `$TMPDIR/jf-e2e-duties`), bei Fehlern auch ein Bild jeder offenen Seite. `JF_E2E_STOP=1` beendet den Lauf beim ersten Fehler. Braucht ebenfalls für jeden Lauf eine frische Demo. Ergebnis: `docs/planning/duties-browser-acceptance.md`.

`documents.cjs` prüft Urkunden und Serienbriefe (#71): Beispiel laden, fehlerhafte und gültige Vorlage hochladen, Auswahl über Seiten, Dokument für Auswahl und alle Treffer, PowerPoint-Vorlage, fehlende Rechte und 390 px. Bilder zur Sichtprüfung landen in `JF_E2E_SHOTS` (Standard: `$TMPDIR/jf-e2e-documents`), die Handbuchbilder erzeugt `scripts/docs/capture-documents.cjs`. Die Beispieldateien erzeugt das Python aus `JF_DEMO_PYTHON`. Jeder Lauf braucht eine frische Demo.

`operations.cjs` prüft Sitzpläne, Atemschutzhinweis und Einsatzbestätigung. Die Demo braucht `--feuerwehr`. Ablauf: Plan aus der Vorlage anlegen, ablehnen lassen, einem Fahrzeug zuordnen, am Tablet besetzen; Hinweis nur auf Atemschutzplätzen; Rechte der Fahrzeugführung; Word-Datei mit geänderten Zeiten; Versand, bei dem jede Person nur ihr eigenes PDF bekommt; fehlendes Ende und fehlende Adresse; eigene Vorlage; 390 px. Den Versand prüft es nur, wenn die Demo PDF umwandeln kann (`PDF_SERVICE_URL` oder `soffice` im `PATH`), sonst den Hinweis darauf (`OPS-8` sagt, was geprüft wurde). Die Mails der Demo liegen als Dateien in `mails` im Demo-Verzeichnis. Das Python aus `JF_DEMO_PYTHON` braucht `pypdf`. Jeder Lauf braucht eine frische Demo.

Das Skript läuft **nur gegen die isolierte Demo** aus `backend/demo.py` (prüft Demo-Verzeichnis, Einstellungen und `localhost`). Es legt bei jedem Lauf eigene Datensätze an; wiederholte Läufe sind möglich. Einladungsmails verlassen die Demo nicht; das Skript erzeugt den Link der offenen Einladung über `manage.py shell`; die Einladung selbst läuft über die echte API.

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

`JF_E2E_SCENARIOS=parent`, `=servicebook`, `=forms`, `=meetings`, `=removal`, `=feedback` oder `=attachments` beschränkt den Lauf. Für `attachments` setzen `JF_E2E_PDF_BYTES` (Standard 4 MiB) die Größe des Test-PDFs und `JF_E2E_FILE_BUDGET_MS` (Standard 6000) das Zeitbudget je Vorschau und Abruf. Der Anmeldecode der Demo gilt nur einmal; lehnt die Demo ihn ab, wartet das Skript auf das nächste 30-Sekunden-Fenster.

### `attachments` gegen den Produktions-Build (mit CSP)

Der Vite-Dev-Server sendet keine Content-Security-Policy. Fehler, die nur in Produktion auftreten (z. B. die PDF-Vorschau, die an `connect-src` scheitert, #75), zeigen sich erst gegen den gebauten Stand mit der CSP aus `frontend/nginx.conf`. Dafür eine eigene Vite-Konfiguration außerhalb des Repositorys anlegen, die `vite.config.ts` importiert und ergänzt:

```js
// /tmp/jf-e2e/vite.prod.mjs
import base from '/pfad/zum/repo/frontend/vite.config.ts'
export default { ...base, root: '/pfad/zum/repo/frontend', cacheDir: '/tmp/jf-e2e/vite-cache',
  build: { outDir: '/tmp/jf-e2e/dist', emptyOutDir: true },
  preview: { port: 5185, proxy: base.server.proxy,
    headers: { 'Content-Security-Policy': '<Wert von default in frontend/nginx.conf, map $jf_csp_policy>' } } }
```

```bash
cd frontend
VITE_BACKEND_URL=http://127.0.0.1:8021 npx vite build --config /tmp/jf-e2e/vite.prod.mjs
VITE_BACKEND_URL=http://127.0.0.1:8021 npx vite preview --config /tmp/jf-e2e/vite.prod.mjs
# Lauf wie oben, mit JF_E2E_URL=http://localhost:5185 JF_E2E_SCENARIOS=attachments
```

Schlägt die Vorschau fehl, nennt die Meldung die fehlgeschlagenen Dateiabrufe sowie CSP- und PDF-Fehler aus der Browserkonsole.
