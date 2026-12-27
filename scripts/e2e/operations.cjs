/*
 * Browser acceptance for seat plans, the breathing apparatus hint and confirmations for employers.
 * Runs only against the isolated demo from backend/demo.py --feuerwehr; see scripts/e2e/README.md.
 * Each run changes demo data: start a fresh demo for every run.
 */
const fs = require('node:fs');
const path = require('node:path');
const { execFileSync } = require('node:child_process');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

const demoDir = process.env.JF_E2E_DEMO_DIR;
if (!demoDir || !path.basename(demoDir).startsWith('jf-manager-demo-')) throw new Error('JF_E2E_DEMO_DIR must name a jf-manager-demo-* directory');
const env = Object.fromEntries(fs.readFileSync(path.join(demoDir, 'demo.env'), 'utf8')
  .trim().split('\n').map((l) => [l.slice(0, l.indexOf('=')), l.slice(l.indexOf('=') + 1)]));
if (env.DJANGO_SETTINGS_MODULE !== 'jf_manager_backend.demo_settings' ||
    path.resolve(env.JF_DEMO_DATABASE) !== path.join(path.resolve(demoDir), 'demo.sqlite3')) {
  throw new Error('Refusing non-isolated database.');
}
const { password } = JSON.parse(fs.readFileSync(path.join(demoDir, 'login.json'), 'utf8'));
const base = process.env.JF_E2E_URL || 'http://127.0.0.1:5174';
if (!/^http:\/\/(127\.0\.0\.1|localhost)[:/]/.test(base)) throw new Error('JF_E2E_URL must be local');
const backend = path.resolve(__dirname, '../../backend');
const python = process.env.JF_DEMO_PYTHON || 'python';
const shots = process.env.JF_E2E_SHOTS || path.join(process.env.TMPDIR || '/tmp', 'jf-e2e-operations');
fs.mkdirSync(shots, { recursive: true });

const results = [];
function record(id, flow, ok, note = '') {
  results.push({ id, flow, ok, note });
  console.log(`${ok ? 'OK  ' : 'FAIL'} ${id} ${flow}${note ? ' – ' + note : ''}`);
}
async function check(id, flow, fn) {
  try {
    const note = await fn();
    record(id, flow, true, note || '');
  } catch (error) {
    record(id, flow, false, String(error.message || error).split('\n')[0]);
  }
}
function assert(condition, message) { if (!condition) throw new Error(message); }

const usedCodes = new Set();
function totp(user) {
  for (let i = 0; i < 40; i++) {
    const code = execFileSync(python, ['manage.py', 'demo_totp', user], { cwd: backend, env: { ...process.env, ...env }, encoding: 'utf8' })
      .trim().split(/\s+/).pop();
    if (!usedCodes.has(code)) { usedCodes.add(code); return code; }
    execFileSync('sleep', ['2']);
  }
  throw new Error('no fresh TOTP code');
}

async function session(browser, user, viewport = { width: 1440, height: 900 }) {
  const context = await browser.newContext({ viewport, deviceScaleFactor: 1, locale: 'de-DE', timezoneId: 'Europe/Berlin' });
  const page = await context.newPage();
  page.setDefaultTimeout(10000);
  await page.addInitScript(`addEventListener('DOMContentLoaded', () => {
    const s = document.createElement('style');
    s.textContent = '[id*="vue-devtools"], [class*="vue-devtools"] { display: none !important; }';
    document.head.append(s);
  });`);
  await page.goto(base + '/login');
  await page.fill('#username', user);
  await page.fill('#password', password);
  await page.getByRole('button', { name: 'Anmelden', exact: true }).click();
  // Leadership accounts need a second factor, the vehicle crew does not.
  const loggedIn = () => !new URL(page.url()).pathname.startsWith('/login');
  const code = page.locator('#mfa-code');
  for (let i = 0; i < 50 && !loggedIn() && !(await code.count()); i++) await page.waitForTimeout(200);
  if (!loggedIn()) {
    await code.fill(totp(user));
    await page.getByRole('button', { name: 'Bestätigen', exact: true }).click();
  }
  await page.waitForURL((url) => !url.pathname.startsWith('/login'), { timeout: 15000 });
  await page.waitForTimeout(1200);
  const later = page.getByRole('button', { name: 'Später entscheiden' });
  if (await later.count()) await later.click();
  return { context, page };
}

/** Runs in the backend's Python, which has the libraries for Word, PDF and e-mail. */
function py(code, ...args) {
  return execFileSync(python, ['-c', code, ...args], { cwd: backend, encoding: 'utf8' }).trim();
}
const docxText = (file) => py('import sys,docx;d=docx.Document(sys.argv[1]);print("\\n".join([p.text for p in d.paragraphs]+[c.text for t in d.tables for r in t.rows for c in r.cells]))', file);

/** The demo writes every e-mail into a file: receiver, attachment name and text of the PDF. */
function mails() {
  const folder = path.join(demoDir, 'mails');
  if (!fs.existsSync(folder)) return [];
  return JSON.parse(py(`
import email, io, json, pathlib, sys
from email import policy
from pypdf import PdfReader
found = []
for file in sorted(pathlib.Path(sys.argv[1]).iterdir()):
    for raw in file.read_bytes().split(b"-" * 79 + b"\\n"):
        if not raw.strip():
            continue
        message = email.message_from_bytes(raw, policy=policy.default)
        for part in message.iter_attachments():
            text = "\\n".join(page.extract_text() for page in PdfReader(io.BytesIO(part.get_content())).pages)
            found.append({"to": str(message["To"]), "name": part.get_filename(), "text": text})
print(json.dumps(found))
`, folder));
}

const api = (page, url, options) => page.evaluate(async ([u, o]) => {
  const token = document.cookie.match(/csrftoken=([^;]+)/)?.[1] ?? '';
  const answer = await fetch('/api/v1' + u, { ...o, headers: { 'Content-Type': 'application/json', 'X-CSRFToken': token } });
  return { status: answer.status, data: await answer.json().catch(() => null) };
}, [url, options ?? {}]);

async function download(page, action, name) {
  const [file] = await Promise.all([page.waitForEvent('download', { timeout: 20000 }), action()]);
  const target = path.join(shots, name);
  await file.saveAs(target);
  return target;
}
const shot = (page, name) => page.screenshot({ path: path.join(shots, `${name}.png`) });
const fits = async (page, name) => {
  const wide = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  assert(wide <= 0, `${name} ist ${wide}px zu breit`);
};
/** Everything a finger has to hit inside the area is at least 44 px high (checkboxes count with their label). */
const touchable = async (area) => {
  const small = await area.evaluate((root) => [...root.querySelectorAll('.p-dialog-content button, .p-dialog-footer button')].filter((b) => b.offsetParent && b.offsetHeight < 44).map((b) => b.getAttribute('aria-label') || b.textContent.trim()));
  assert(!small.length, `zu klein zum Tippen: ${small.join(', ')}`);
};

(async () => {
  const browser = await chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {});
  try {
    const { page } = await session(browser, 'einsatzleitung');
    const errors = [];
    page.on('pageerror', (error) => errors.push(error.message));
    const operations = (await api(page, '/operations/')).data;
    const running = operations.find((row) => row.status === 'open');
    const finished = operations.find((row) => row.status === 'finalized');
    const vehicles = (await api(page, `/operations/${running.id}/`)).data.vehicles;
    const lf = vehicles.find((line) => line.vehicle_ref.name === 'LF 10');
    const dialog = page.getByRole('dialog');

    await check('OPS-1', 'Sitzplan aus der Vorlage Löschgruppenfahrzeug anlegen und anpassen', async () => {
      await page.goto(base + '/einsaetze/sitzplaene');
      await page.getByRole('button', { name: 'Neuer Sitzplan' }).click();
      await dialog.getByLabel('Name', { exact: true }).fill('LF 10 mit Zusatzplatz');
      await dialog.getByRole('button', { name: 'Melder entfernen' }).click();
      const row = dialog.getByRole('group', { name: 'Reihe 2' });
      await row.getByRole('button', { name: 'Platz hinzufügen' }).click();
      await row.getByRole('textbox').last().fill('Praktikant');
      assert(!(await dialog.getByRole('button', { name: 'Maschinist entfernen' }).count()), 'Maschinist lässt sich entfernen');
      await shot(page, 'seat-plan-dialog');
      await dialog.getByRole('button', { name: 'Speichern' }).click();
      await page.locator('li', { hasText: 'LF 10 mit Zusatzplatz' }).filter({ hasText: '0 Fahrzeuge' }).waitFor();
    });

    await check('OPS-2', 'Doppelte Bezeichnung wird mit Grund abgelehnt', async () => {
      await page.getByRole('button', { name: 'LF 10 mit Zusatzplatz bearbeiten' }).click();
      await dialog.getByRole('group', { name: 'Reihe 2' }).getByRole('textbox').last().fill('Maschinist');
      await dialog.getByRole('button', { name: 'Speichern' }).click();
      await dialog.getByText('Jede Bezeichnung darf nur einmal vorkommen').waitFor();
      await page.keyboard.press('Escape');
      await dialog.waitFor({ state: 'hidden' });
    });

    await check('OPS-3', 'Sitzplan einem Fahrzeug zuordnen', async () => {
      await page.getByRole('combobox', { name: 'Sitzplan für LF 10' }).click();
      await page.getByRole('option', { name: 'LF 10 mit Zusatzplatz' }).click();
      await page.locator('li', { hasText: 'LF 10 mit Zusatzplatz' }).filter({ hasText: '1 Fahrzeug' }).last().waitFor();
      await page.reload();
      await page.getByRole('combobox', { name: 'Sitzplan für LF 10' }).filter({ hasText: 'LF 10 mit Zusatzplatz' }).waitFor();
      await shot(page, 'seat-plans');
    });

    const tablet = await session(browser, 'fahrzeugfuehrung', { width: 1280, height: 800 });
    tablet.page.on('pageerror', (error) => errors.push(error.message));
    await check('OPS-4', 'Tablet zeigt den Sitzplan nach Reihen und besetzt den neuen Platz', async () => {
      await tablet.page.goto(`${base}/einsaetze/${running.id}/fahrzeug/${lf.id}`);
      const second = tablet.page.getByRole('group', { name: 'Sitzreihe 2' });
      await second.getByRole('button', { name: /Praktikant/ }).click();
      const person = tablet.page.locator('.picker li button').first();
      const name = (await person.locator('strong, span').first().textContent()).trim();
      await person.click();
      const move = tablet.page.getByRole('alertdialog').getByRole('button').last();
      if (await move.count()) await move.click();
      await tablet.page.waitForTimeout(2500);
      await tablet.page.reload();
      const seat = await second.getByRole('button', { name: /Praktikant/ }).textContent();
      assert(!seat.includes('Frei'), 'Platz ist nach dem Neuladen wieder frei');
      await shot(tablet.page, 'tablet-crew');
      return `${name} sitzt auf Praktikant`;
    });

    await check('OPS-5', 'Atemschutzhinweis nur auf Atemschutzplätzen, ohne Grund, Platz bleibt besetzbar', async () => {
      const answer = (await api(tablet.page, `/operations/${running.id}/crew-candidates/?vehicle=${lf.id}`)).data;
      const keys = [...new Set(answer.results.flatMap((row) => Object.keys(row)))].sort().join();
      assert(keys === 'department,id,may_drive,name,on_vehicle,respiratory_ready', `Felder: ${keys}`);
      const report = (await api(tablet.page, `/operations/${running.id}/vehicles/${lf.id}/report/`)).data;
      const missing = new Set(answer.results.filter((row) => row.respiratory_ready === false).map((row) => row.id));
      const flagged = report.people.filter((row) => missing.has(row.member));
      const breathing = new Set(report.seats.filter((seat) => seat.respiratory).map((seat) => seat.key));
      const expected = flagged.filter((row) => breathing.has(row.seat)).length;
      assert(missing.size, 'Demo ohne Person mit fehlendem Nachweis');
      const shown = await tablet.page.locator('.seat', { hasText: 'Atemschutz prüfen' }).count();
      assert(shown === expected, `${shown} Hinweise statt ${expected}`);
      await tablet.page.getByRole('group', { name: 'Sitzreihe 2' }).getByRole('button', { name: /Angriff, Führung/ }).click();
      const inPicker = await tablet.page.locator('.picker', { hasText: 'Atemschutz prüfen' }).count();
      assert(expected || inPicker, 'Hinweis erscheint nirgends');
      await tablet.page.getByRole('group', { name: 'Sitzreihe 2' }).getByRole('button', { name: /Praktikant/ }).click();
      assert(!(await tablet.page.locator('.picker', { hasText: 'Atemschutz prüfen' }).count()), 'Hinweis auch ohne Atemschutzplatz');
      return `${missing.size} Personen ohne vollständige Nachweise, ${shown} auf Atemschutzplätzen`;
    });

    await check('OPS-6', 'Fahrzeugführung bekommt weder Knopf noch Daten der Bestätigung', async () => {
      const own = `/operations/${running.id}/confirmations/`;
      const member = (await api(page, own)).data.people[0].member;
      const body = { method: 'POST', body: JSON.stringify({ people: [{ member }] }) };
      const states = [(await api(tablet.page, own)).status, (await api(tablet.page, own, body)).status, (await api(tablet.page, own + 'download/', body)).status];
      assert(states.join() === '403,403,403', `Antworten ${states}`);
      await tablet.page.goto(`${base}/einsaetze/${running.id}`);
      await tablet.page.getByRole('button', { name: 'Drucken' }).waitFor();
      assert(!(await tablet.page.getByRole('button', { name: 'Einsatzbestätigung' }).count()), 'Knopf sichtbar');
      await tablet.page.goto(`${base}/einsaetze/sitzplaene`);
      await tablet.page.waitForTimeout(1500);
      assert(!(await tablet.page.getByRole('button', { name: 'Neuer Sitzplan' }).count()), 'Sitzpläne offen');
    });
    await tablet.context.close();

    const openDialog = async (id) => {
      await page.goto(`${base}/einsaetze/${id}`);
      await page.getByRole('button', { name: 'Einsatzbestätigung' }).click();
      await dialog.locator('.person').first().waitFor();
    };
    const names = async () => (await dialog.locator('.person strong:not(.until)').allTextContents()).map((name) => name.trim());
    const choose = async (...wanted) => {
      const all = dialog.getByLabel(/Alle auswählen/);
      if (!(await all.isChecked())) await all.check();
      await all.uncheck();
      for (const name of wanted) await dialog.getByLabel(name, { exact: true }).check();
    };
    let people = [];

    await check('OPS-7', 'Word-Datei für zwei Personen mit geändertem Aufschlag und Ende', async () => {
      await openDialog(finished.id);
      people = await names();
      await choose(people[0], people[1]);
      const extra = dialog.getByLabel('Aufschlag nach dem Ende');
      await extra.fill('90');
      await extra.press('Tab');
      const row = dialog.locator('.person').nth(1);
      const end = row.getByLabel('Ende');
      const [day] = (await end.inputValue()).split('T');
      await end.fill(`${day}T20:00`);
      const until = `${day.split('-').reverse().join('.')}, 21:30`;
      assert((await row.locator('.until').textContent()).includes(until), 'Vorschau rechnet falsch');
      await shot(page, 'confirmation-dialog');
      const text = docxText(await download(page, () => dialog.getByRole('button', { name: 'Als Word herunterladen' }).click(), 'bestaetigung.docx'));
      for (const part of [people[0], people[1], `${until} Uhr`, '90 Minuten', 'Nicht arbeitsfähig bis']) assert(text.includes(part), `„${part}“ fehlt`);
      assert(!text.includes(people[2]), 'nicht gewählte Person steht in der Datei');
      assert(!/Atemschutz|Küchenbrand|Wiesengrund/.test(text), 'Einsatzdetails in der Datei');
      return until;
    });

    const { data: options } = await api(page, `/operations/${finished.id}/confirmations/`);
    if (options.pdf_available) {
      await check('OPS-8', 'Versand: jede Person bekommt nur ihr eigenes PDF', async () => {
        const before = mails().length;
        await dialog.getByRole('button', { name: 'An 2 Personen senden (PDF)' }).click();
        await dialog.locator('.person', { hasText: 'gesendet' }).nth(1).waitFor({ timeout: 60000 });
        const sent = mails().slice(before);
        assert(sent.length === 2, `${sent.length} Mails`);
        assert(new Set(sent.map((mail) => mail.to)).size === 2, 'gleiche Adresse');
        for (const [index, name] of [people[0], people[1]].entries()) {
          const own = sent.filter((mail) => mail.text.includes(name));
          assert(own.length === 1, `${name}: ${own.length} Blätter`);
          assert(!own[0].text.includes(people[1 - index]), 'fremder Name im PDF');
        }
        await shot(page, 'confirmation-sent');
        return sent[0].name;
      });

      await check('OPS-9', 'Wer schon eine Bestätigung hat, ist nicht mehr vorausgewählt', async () => {
        await openDialog(finished.id);
        assert(!(await dialog.getByLabel(people[0], { exact: true }).isChecked()), 'noch ausgewählt');
        assert(await dialog.getByLabel(people[2], { exact: true }).isChecked(), 'andere Person fehlt');
      });
    } else {
      await check('OPS-8', 'Ohne PDF-Umwandlung: Hinweis statt Versand', async () => {
        await dialog.getByText('auf diesem Server nicht eingerichtet').waitFor();
        assert(!(await dialog.getByRole('button', { name: /senden \(PDF\)/ }).count()), 'Versand angeboten');
        return 'PDF-Versand NICHT geprüft, weder PDF_SERVICE_URL noch soffice';
      });
    }

    await check('OPS-10', 'Laufender Einsatz: ohne Ende geht nichts, fehlende Adressen werden genannt', async () => {
      const current = (await api(page, `/operations/${running.id}/confirmations/`)).data.people;
      const open = current.find((person) => !person.ended_at);
      const silent = current.find((person) => !person.has_email);
      assert(open && silent, 'Demo ohne passende Personen');
      await openDialog(running.id);
      await choose(open.name);
      await dialog.getByText(`Bei ${open.name} fehlt das Ende`).waitFor();
      assert(await dialog.getByRole('button', { name: 'Als Word herunterladen' }).isDisabled(), 'Word trotz fehlendem Ende');
      await choose(silent.name);
      if (options.pdf_available) {
        await dialog.getByText(`Ohne E-Mail-Adresse: ${silent.name}`).waitFor();
        assert(await dialog.getByRole('button', { name: /senden \(PDF\)/ }).isDisabled(), 'Versand ohne Adresse');
      }
      const answer = await api(page, `/operations/${running.id}/confirmations/`, { method: 'POST', body: JSON.stringify({ people: [{ member: silent.member }] }) });
      assert(answer.status === 400, `Server antwortet ${answer.status}`);
    });

    await check('OPS-11', 'Eigene Word-Vorlage hochladen und verwenden', async () => {
      const admin = await session(browser, 'admin');
      const write = (name, text) => {
        const file = path.join(shots, name);
        py('import sys,docx;d=docx.Document();d.add_paragraph(sys.argv[2]);d.save(sys.argv[1])', file, text);
        return file;
      };
      await admin.page.goto(base + '/members/document-templates');
      await admin.page.getByRole('button', { name: 'Vorlage hochladen' }).click();
      const form = admin.page.getByRole('dialog');
      await form.locator('.template-form__field', { hasText: 'Art' }).locator('.p-select').click();
      await admin.page.getByRole('option', { name: 'Einsatzbestätigung' }).click();
      await form.locator('.template-form__field', { hasText: 'Gilt für' }).locator('.p-select').click();
      await admin.page.getByRole('option', { name: /Ganze Organisation/ }).click();
      await admin.page.setInputFiles('#template-file', write('privat.docx', '{{ geburtsdatum }}'));
      await admin.page.fill('#template-name', 'Bescheinigung Stadt');
      await form.getByRole('button', { name: 'Hochladen', exact: true }).click();
      await form.getByText('Unbekannter Platzhalter „geburtsdatum“').waitFor();
      await admin.page.setInputFiles('#template-file', write('eigene.docx', 'Stadt Musterstadt: {{ name }}, frei ab {{ nicht_arbeitsfaehig_bis }}'));
      await form.getByRole('button', { name: 'Hochladen', exact: true }).click();
      await admin.page.locator('.templates__row', { hasText: 'Bescheinigung Stadt' }).filter({ hasText: 'Einsatzbestätigung' }).waitFor();
      await admin.context.close();
      await openDialog(finished.id);
      await dialog.getByText('Bescheinigung Stadt').waitFor();
      await choose(people[2]);
      const text = docxText(await download(page, () => dialog.getByRole('button', { name: 'Als Word herunterladen' }).click(), 'eigene-vorlage.docx'));
      assert(text.startsWith(`Stadt Musterstadt: ${people[2]}, frei ab `), text.slice(0, 80));
    });

    await check('OPS-12', 'Handyansicht 390 px', async () => {
      await page.setViewportSize({ width: 390, height: 844 });
      await page.goto(base + '/einsaetze/sitzplaene');
      await page.getByRole('heading', { name: 'Fahrzeuge' }).waitFor();
      await fits(page, 'Sitzpläne');
      await shot(page, 'mobile-seat-plans');
      await page.getByRole('button', { name: 'LF 10 mit Zusatzplatz bearbeiten' }).click();
      await dialog.getByRole('group', { name: 'Reihe 2' }).waitFor();
      await touchable(dialog);
      await shot(page, 'mobile-seat-plan-dialog');
      await openDialog(finished.id);
      await fits(page, 'Einsatz');
      await touchable(dialog);
      await shot(page, 'mobile-confirmation');
    });
    assert(!errors.length, errors.join('; '));
  } finally {
    await browser.close();
  }
  const failed = results.filter((result) => !result.ok);
  console.log(`${results.length - failed.length}/${results.length} bestanden, Bilder in ${shots}`);
  process.exit(failed.length ? 1 : 0);
})();
