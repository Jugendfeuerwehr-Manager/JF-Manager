/*
 * Browser acceptance for answers of the staff, reminders, hidden services and the calendar
 * subscription (#57), with screenshots for the handbook.
 * Runs only against the isolated demo from backend/demo.py; see scripts/e2e/README.md.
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
const shots = process.env.JF_E2E_SHOTS || path.join(process.env.TMPDIR || '/tmp', 'jf-e2e-duties');
fs.mkdirSync(shots, { recursive: true });

const pageErrors = [];
const results = [];
function record(id, flow, ok, note = '') {
  results.push({ id, flow, ok, note });
  console.log(`${ok ? 'OK  ' : 'FAIL'} ${id} ${flow}${note ? ' – ' + note : ''}`);
}
let browser;
// A listener started before a click that fails would otherwise end the process without a result.
process.on('unhandledRejection', () => {});
async function check(id, flow, fn) {
  try {
    const note = await fn();
    record(id, flow, true, note || '');
  } catch (error) {
    record(id, flow, false, String(error.message || error).split('\n').slice(0, 4).join(' | '));
    const open = (browser?.contexts() ?? []).flatMap((context) => context.pages());
    await Promise.all(open.map((page, index) => page.screenshot({ path: path.join(shots, `fail-${id}-${index}.png`) }).catch(() => {})));
    if (process.env.JF_E2E_STOP) { console.log('Abbruch nach dem ersten Fehler (JF_E2E_STOP)'); process.exit(1); }
  }
}
function assert(condition, message) { if (!condition) throw new Error(message); }

const usedCodes = new Set();
function totp(user) {
  for (let i = 0; i < 40; i++) {
    const code = execFileSync(python, ['manage.py', 'demo_totp', user], { cwd: backend, env: { ...process.env, ...env }, encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] })
      .trim().split(/\s+/).pop();
    if (!usedCodes.has(code)) { usedCodes.add(code); return code; }
    execFileSync('sleep', ['2']);
  }
  throw new Error('no fresh TOTP code');
}

/** Runs Python in the demo process environment; the last printed line is JSON. */
function django(code) {
  const out = execFileSync(python, ['manage.py', 'shell', '-c', `import json\n${code}`], {
    cwd: backend, env: { ...process.env, ...env, PIPENV_DONT_LOAD_ENV: '1' }, encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'],
  }).trim().split('\n');
  return JSON.parse(out[out.length - 1]);
}

const HIDE_DEVTOOLS = `addEventListener('DOMContentLoaded', () => {
    const s = document.createElement('style');
    s.textContent = '[id*="vue-devtools"], [class*="vue-devtools"] { display: none !important; }';
    document.head.append(s);
  });`;
const DESKTOP = { width: 1440, height: 900 };
const PHONE = { width: 390, height: 844 };
async function session(browser, user, viewport = DESKTOP, colorScheme = 'light') {
  const context = await browser.newContext({ viewport, colorScheme, deviceScaleFactor: 1, locale: 'de-DE' });
  context.setDefaultTimeout(10000);
  const page = await context.newPage();
  page.on('pageerror', (error) => pageErrors.push(`${user}: ${error.message}`));
  await page.addInitScript(HIDE_DEVTOOLS);
  await page.goto(base + '/login');
  await page.fill('#username', user);
  await page.fill('#password', password);
  await page.getByRole('button', { name: 'Anmelden', exact: true }).click();
  const inside = page.waitForURL((url) => !url.pathname.startsWith('/login'), { timeout: 100000 });
  const code = page.locator('#mfa-code');
  await Promise.race([inside, code.waitFor({ timeout: 20000 })]);
  if (await code.count()) { // only accounts that must have a second factor
    for (let attempt = 0; attempt < 2; attempt++) {
      await code.fill(totp(user));
      await page.getByRole('button', { name: 'Bestätigen', exact: true }).click();
      const throttled = page.getByText(/gedrosselt/);
      const done = await Promise.race([inside.then(() => true), throttled.waitFor({ timeout: 40000 }).then(() => false)]);
      if (done) break;
      const wait = Number((await throttled.innerText()).match(/(\d+) Sekunden/)?.[1] ?? 60); // the login limit is on purpose
      await page.waitForTimeout((wait + 1) * 1000);
    }
  }
  await inside;
  await page.waitForTimeout(1200);
  const later = page.getByRole('button', { name: 'Später entscheiden' });
  if (await later.count()) await later.click();
  return { context, page };
}

async function api(page, method, url, data) {
  const cookies = await page.context().cookies();
  const csrf = cookies.find((c) => c.name === 'csrftoken')?.value ?? '';
  const response = await page.request.fetch(base + '/api/v1' + url, {
    method, data, headers: { 'X-CSRFToken': csrf, Referer: base + '/' },
  });
  let body = null;
  try { body = await response.json(); } catch { body = null; }
  return { status: response.status(), body };
}

const settle = (page, ms = 1200) => page.waitForTimeout(ms);
async function shot(target, name, page = target) {
  await page.evaluate(() => document.querySelectorAll('.p-toast-message').forEach((e) => e.remove()));
  const size = page.viewportSize();
  // A card higher than the window would show the sticky page header in the middle.
  if (target !== page) { await page.setViewportSize({ width: size.width, height: 2000 }); await page.waitForTimeout(300); }
  await target.screenshot({ path: path.join(shots, name) });
  await page.setViewportSize(size);
}
const day = (offset) => {
  const date = new Date(Date.now() + offset * 86400000);
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
};
async function noOverflow(page) {
  const width = await page.evaluate(() => document.documentElement.scrollWidth);
  assert(width <= page.viewportSize().width, `Seite ist ${width} px breit`);
}
async function openTab(page, id, tab) {
  await page.goto(`${base}/training/sessions/${id}/plan`);
  const direct = page.getByRole('button', { name: 'Teilnahme', exact: true });
  const more = page.getByRole('button', { name: 'Weitere Aktionen' });
  await more.first().waitFor();
  if (await direct.count()) await direct.first().click();
  else { await more.first().click(); await page.getByRole('menuitem', { name: 'Teilnahme' }).click(); }
  await page.getByRole('tablist', { name: 'Teilnahme' }).waitFor();
  await page.getByRole('tab', { name: new RegExp(`^${tab}`) }).click();
}
/** Opens the participation dialog, runs `change`, saves, and expects the server to accept it. */
async function configure(page, id, change) {
  await openTab(page, id, 'Teilnahme');
  await page.locator('#part-staff-request').waitFor();
  await change(page.getByRole('dialog'));
  const saved = page.waitForResponse((r) => r.url().includes(`/participation/sessions/${id}/config/`) && r.request().method() !== 'GET');
  await page.getByRole('dialog').getByRole('button', { name: /^Speichern/ }).click();
  const response = await saved;
  assert(response.ok(), `Speichern: HTTP ${response.status()}`);
}

(async () => {
  browser = await chromium.launch({ headless: true, executablePath: process.env.CHROME_PATH || undefined });
  const TITLE = 'Atemschutz-Gewöhnung', HIDDEN = 'Personalgespräch Nord';
  const accounts = django(`
from django.contrib.auth import get_user_model
print(json.dumps({u.username: [u.pk, u.get_full_name()] for u in get_user_model().objects.filter(account_kind="staff")}))`);

  // ── Settings of the department (department youth director) ────────────────
  const lead = await session(browser, 'leitung.mitte');
  await check('D1', 'Einstellungen: Grund verlangen, zweiten Zeitpunkt ergänzen, Personenkreis anlegen', async () => {
    const page = lead.page;
    await page.goto(base + '/settings/service');
    await page.locator('#defaults-scope').waitFor();
    await page.locator('#defaults-scope').selectOption({ label: 'Jugendfeuerwehr Musterstadt-Mitte' });
    await page.getByLabel('Absagen brauchen einen Grund').check();
    await page.locator('#defaults-open-add').selectOption('48');
    const saved = page.waitForResponse((r) => r.url().includes('/participation/defaults/') && r.request().method() === 'PUT');
    const cardOf = (title) => page.locator('.settings-category-card, section, .p-card').filter({ has: page.getByRole('heading', { name: title }) }).last();
    await cardOf('Teilnahme und Erinnerungen').getByRole('button', { name: 'Speichern' }).click();
    assert((await saved).ok(), 'Speichern abgelehnt');
    await settle(page);
    await shot(cardOf('Teilnahme und Erinnerungen'), 'settings-duties.png', page);

    await page.getByRole('button', { name: 'Personenkreis anlegen' }).click();
    await page.fill('#circle-name', 'Atemschutz');
    await page.locator('.p-multiselect', { has: page.locator('#circle-users') }).click();
    await page.getByRole('option', { name: accounts['betreuer.mitte'][1] }).click();
    await page.getByRole('option', { name: accounts['leitung.mitte'][1] }).click();
    await page.keyboard.press('Escape');
    const created = page.waitForResponse((r) => r.url().includes('/participation/circles/') && r.request().method() === 'POST');
    await page.getByRole('dialog').getByRole('button', { name: 'Speichern' }).click();
    assert((await created).status() === 201, 'Kreis nicht angelegt');
    await page.locator('.circles__name', { hasText: 'Atemschutz' }).waitFor();
    return 'gespeichert, Kreis „Atemschutz“ mit 2 Personen';
  });

  // ── Publishing asks the circle ────────────────────────────────────────────
  const planner = await session(browser, 'ausbilder');
  const groups = (await api(planner.page, 'GET', '/groups/?limit=200')).body.results;
  const inMitte = groups.find((g) => g.name === 'Gruppe 1'), inNord = groups.find((g) => g.name === 'Gruppe Nord');
  let duty;
  await check('D2', 'Dienst mit Personenkreis veröffentlichen fragt genau diese Personen', async () => {
    const draft = await api(planner.page, 'POST', '/training/sessions/', {
      title: TITLE, date: day(6), start_time: '18:00', end_time: '20:00', location: 'Atemschutzstrecke',
      department: inMitte.department, group_ids: [inMitte.id], status: 'draft',
    });
    assert(draft.status === 201, `Anlegen: HTTP ${draft.status} ${JSON.stringify(draft.body)}`);
    duty = draft.body.id;
    await configure(planner.page, duty, async (dialog) => {
      await dialog.locator('label', { hasText: 'Atemschutz' }).locator('input[type=checkbox]').check();
    });
    const { body: current } = await api(planner.page, 'GET', `/training/sessions/${duty}/`);
    const published = await api(planner.page, 'PATCH', `/training/sessions/${duty}/`, { status: 'published', revision: current.revision });
    assert(published.status === 200, `Veröffentlichen: HTTP ${published.status} ${JSON.stringify(published.body)}`);
    const { body } = await api(planner.page, 'GET', `/participation/sessions/${duty}/staff-responses/`);
    assert(body.counts.total === 2 && body.counts.open === 2, JSON.stringify(body.counts));
    return `${body.counts.open} offen`;
  });

  // ── Invitation on the phone, decline with a mandatory reason ─────────────
  const carer = await session(browser, 'betreuer.mitte', PHONE);
  await check('D3', 'Handy: Hinweis auf der Übersicht, Einladung im Eingang öffnet den Dienst', async () => {
    const page = carer.page;
    await page.goto(base + '/');
    await page.locator('.open-duties').getByText(TITLE).waitFor();
    await noOverflow(page);
    await page.goto(base + '/eingang'); await settle(page);
    const entry = page.locator('.inbox-card', { hasText: TITLE }).first();
    await entry.waitFor();
    const { body } = await api(page, 'GET', '/my/duties/');
    const own = (body.results ?? body.duties ?? body).find((d) => d.id === duty);
    assert(own && own.state === null || own.state === 'open', `Status: ${JSON.stringify(own?.state)}`);
    await entry.getByRole('link').or(entry.getByRole('button', { name: /öffnen|ansehen/i })).first().click();
    await page.waitForURL(`**/ich/dienste/${duty}`);
    await page.getByText('Deine Rückmeldung fehlt noch.').waitFor();
    await noOverflow(page);
    await shot(page, 'duty-answer.png');
    return 'offen, Eingang führt zu /ich/dienste/:id';
  });
  await check('D4', 'Handy: Absage nur mit Grund', async () => {
    const page = carer.page;
    await page.locator('.answer__buttons').getByRole('button', { name: 'Absagen' }).click();
    const sheet = page.getByRole('dialog');
    await sheet.getByRole('button', { name: 'Absagen', exact: true }).click();
    await sheet.getByText('Bitte wähle einen Grund.').waitFor();
    await sheet.getByText('Familie', { exact: true }).click();
    await sheet.locator('#decline-note').fill('Geburtstag');
    await noOverflow(page);
    await shot(page, 'duty-decline.png');
    await sheet.getByRole('button', { name: 'Absagen', exact: true }).click();
    await page.getByText('Du hast abgesagt (Familie).').waitFor();
    return 'ohne Grund abgelehnt, mit Grund gespeichert';
  });

  // ── Planner ───────────────────────────────────────────────────────────────
  await check('D5', 'Planende sehen Zahlen und Grund; Betreuende sehen keinen Grund', async () => {
    const page = planner.page;
    await openTab(page, duty, 'Meldungen');
    const panel = page.locator('.staff');
    await panel.getByText('Geburtstag').waitFor();
    const counts = await panel.locator('.staff__counts strong').innerText();
    assert(/1 abgesagt/.test(counts) && /1 offen/.test(counts), counts);
    await shot(panel, 'duty-responses.png', page);
    const seen = await api(lead.page, 'GET', `/my/duties/${duty}/`);
    assert(seen.status === 200 && !JSON.stringify(seen.body).includes('Geburtstag'), 'Grund in „Meine Dienste“ sichtbar');
    return counts;
  });

  // ── Reminder ──────────────────────────────────────────────────────────────
  await check('D6', 'Erinnerung geht einmal an die offene Person, nicht an die abgesagte', async () => {
    const run = django(`
from datetime import timedelta
from notifications.models import InboxItem, ReminderDispatch
from notifications.reminders import due_times, run_due_reminders
from participation.models import SessionParticipation
from participation.service import effective_defaults
from participation.staff_responses import staff_deadline
from training.models import TrainingSession
session = TrainingSession.objects.get(pk=${duty})
defaults = effective_defaults(session.department_id)
due = max(due_times(staff_deadline(session, session.participation, defaults), defaults["reminders_open"], defaults))
moment = (due if not isinstance(due, tuple) else due[-1]) + timedelta(minutes=1)
run_due_reminders(moment); first = list(ReminderDispatch.objects.filter(session=session, member=None).values_list("user__username", "series"))
run_due_reminders(moment + timedelta(minutes=1)); again = ReminderDispatch.objects.filter(session=session, member=None).count()
print(json.dumps({"first": first, "again": again}))`);
    assert(JSON.stringify(run.first) === JSON.stringify([['leitung.mitte', 'open']]), JSON.stringify(run));
    assert(run.again === 1, `zweiter Lauf: ${run.again}`);
    await lead.page.goto(base + '/eingang'); await settle(lead.page);
    const entry = lead.page.locator('.inbox-card', { hasText: TITLE });
    assert(/Rückmeldung|Erinnerung/.test(await entry.first().innerText()), await entry.first().innerText());
    return 'leitung.mitte erinnert, zweiter Lauf ohne neue Nachricht';
  });

  await check('D7', 'Zusage am Desktop; Planende sehen 1 zugesagt, 1 abgesagt', async () => {
    const page = lead.page;
    await page.goto(`${base}/ich/dienste/${duty}`);
    await page.locator('.answer__buttons').getByRole('button', { name: 'Zusagen' }).click();
    await page.getByText('Du hast zugesagt.').waitFor();
    const { body } = await api(planner.page, 'GET', `/participation/sessions/${duty}/staff-responses/`);
    assert(body.counts.yes === 1 && body.counts.no === 1 && body.counts.open === 0, JSON.stringify(body.counts));
    return JSON.stringify(body.counts);
  });

  // ── Hidden service in Nord ────────────────────────────────────────────────
  await check('D8', 'Verborgener Dienst: für Betreuer unsichtbar, für Ausgewählte gekennzeichnet', async () => {
    const created = await api(planner.page, 'POST', '/training/sessions/', {
      title: HIDDEN, date: day(3), start_time: '19:00', end_time: '20:00', location: 'Büro Nord',
      department: inNord.department, group_ids: [inNord.id], status: 'published',
      restricted: true, staff_request: true, staff_users: [accounts['leitung.nord'][0]],
    });
    assert(created.status === 201, `Anlegen: HTTP ${created.status} ${JSON.stringify(created.body)}`);
    const id = created.body.id, service = created.body.linked_service_id;
    assert(service, 'kein Dienstbucheintrag');
    const reader = await session(browser, 'betreuer.nord');
    const open = (await api(reader.page, 'GET', '/training/sessions/?limit=100')).body;
    const other = (open.results ?? open).find((row) => row.department === inNord.department && row.linked_service_id);
    for (const url of [`/training/sessions/${other.id}/`, `/servicebook/services/${other.linked_service_id}/`]) {
      assert((await api(reader.page, 'GET', url)).status === 200, `Gegenprobe ${url} nicht lesbar`);
    }
    for (const url of [`/training/sessions/${id}/`, `/training/sessions/${id}/handout/`, `/my/duties/${id}/`, `/servicebook/services/${service}/`]) {
      const answer = await api(reader.page, 'GET', url);
      assert(answer.status === 404, `${url}: HTTP ${answer.status}`);
    }
    for (const url of ['/training', '/servicebook', '/', '/eingang', '/ich/dienste']) {
      await reader.page.goto(base + url); await settle(reader.page, 1500);
      assert(!(await reader.page.locator('body').innerText()).includes(HIDDEN), `Titel auf ${url} sichtbar`);
    }
    await reader.context.close();
    const chosen = await session(browser, 'leitung.nord');
    await chosen.page.goto(`${base}/ich/dienste/${id}`);
    await chosen.page.getByText('Nur für Ausgewählte').first().waitFor();
    await chosen.context.close();
    return '404 bzw. kein Titel auf 5 Seiten; Ausgewählte sehen den Hinweis';
  });

  // ── Calendar subscription ─────────────────────────────────────────────────
  const phone = carer.page;
  await check('D9', 'Kalender-Abo ist aus, bis die Organisation es erlaubt', async () => {
    await phone.goto(base + '/profile');
    await phone.getByText('Kalender-Abos sind für diese Organisation ausgeschaltet.').waitFor();
    const denied = await api(phone, 'POST', '/my/calendar/', { name: 'Handy' });
    assert(denied.status >= 400 && denied.status < 500, `HTTP ${denied.status}`);
    const admin = await session(browser, 'admin');
    await admin.page.goto(base + '/settings/service');
    await admin.page.locator('#calendar_feed').click();
    const saved = admin.page.waitForResponse((r) => r.url().includes('/settings/') && ['PUT', 'PATCH', 'POST'].includes(r.request().method()));
    await admin.page.locator('form').filter({ has: admin.page.locator('#calendar_feed') }).getByRole('button', { name: /Speichern/ }).click();
    assert((await saved).ok(), 'Einstellung nicht gespeichert');
    await admin.context.close();
    return `vorher HTTP ${denied.status}, danach freigeschaltet`;
  });

  let feed = '';
  const fetchFeed = (url, options) => fetch(url, { redirect: 'manual', ...options });
  await check('D10', 'Abo anlegen verlangt erneute Bestätigung; Adresse nur einmal sichtbar', async () => {
    const key = (await phone.context().cookies()).find((c) => c.name === 'sessionid').value;
    django(`
from importlib import import_module
from django.conf import settings
from users.mfa import REAUTH_KEY
session = import_module(settings.SESSION_ENGINE).SessionStore(session_key="${key}")
session[REAUTH_KEY] = session[REAUTH_KEY] - 3600
session.save()
print(json.dumps(True))`);
    await phone.goto(base + '/profile');
    await phone.fill('#calendar-name', 'Mein Handy');
    await phone.getByRole('button', { name: 'Abo anlegen' }).click();
    const stepUp = phone.getByRole('dialog', { name: 'Aktion bestätigen' });
    await stepUp.locator('#step-up-password').fill(password);
    if (await stepUp.locator('#step-up-code').count()) await stepUp.locator('#step-up-code').fill(totp('betreuer.mitte'));
    await stepUp.getByRole('button', { name: 'Bestätigen', exact: true }).click();
    const field = phone.locator('.secret__url');
    await field.waitFor();
    const url = new URL(await field.inputValue());
    assert(/^\/api\/v1\/calendar\/[A-Za-z0-9_-]{43}\.ics$/.test(url.pathname), 'unerwartete Adresse');
    feed = base + url.pathname;
    const secret = url.pathname.split('/').pop().replace('.ics', '');
    await noOverflow(phone);
    const stored = await phone.evaluate(() => JSON.stringify({ ...localStorage, ...sessionStorage }));
    assert(!stored.includes(secret), 'Adresse liegt im Browserspeicher');
    await phone.reload();
    await phone.locator('.calendar-abo li', { hasText: 'Mein Handy' }).waitFor();
    assert(!(await phone.content()).includes(secret), 'Adresse nach dem Neuladen noch sichtbar');
    assert(!JSON.stringify((await api(phone, 'GET', '/my/calendar/')).body).includes(secret), 'Adresse in der API-Antwort');
    await shot(phone.locator('.calendar-abo'), 'calendar-subscription.png', phone);
    return 'Bestätigung verlangt, 43 Zeichen Zufall, nach Neuladen weg';
  });
  await check('D11', 'Abruf ohne Cookies: nur eigene Dienste mit Status, keine Namen und Gründe', async () => {
    const response = await fetchFeed(feed);
    const text = (await response.text()).replace(/\r\n[ \t]/g, '');
    assert(response.status === 200 && response.headers.get('content-type').startsWith('text/calendar'), `HTTP ${response.status}`);
    assert(!response.headers.get('set-cookie'), 'Abruf setzt ein Cookie');
    assert(response.headers.get('cache-control').includes('no-store'), 'zwischenspeicherbar');
    assert(text.includes(`(-) ${TITLE}`), 'Absage fehlt');
    for (const secret of ['Geburtstag', 'Familie', HIDDEN, 'Führungsbesprechung', ...Object.values(accounts).map((a) => a[1]).filter(Boolean)]) {
      assert(!text.includes(secret), `Kalender enthält „${secret}“`);
    }
    const written = await fetchFeed(feed, { method: 'POST', body: 'x' });
    assert(written.status === 405, `POST: HTTP ${written.status}`);
    const api403 = await fetchFeed(base + '/api/v1/my/duties/', { headers: { Authorization: `Bearer ${feed.split('/').pop().replace('.ics', '')}` } });
    assert([401, 403].includes(api403.status), `Token öffnet die API: HTTP ${api403.status}`);
    return `${(text.match(/BEGIN:VEVENT/g) || []).length} Termine, POST 405, Token gilt nirgends sonst`;
  });
  await check('D12', 'Widerrufen sperrt sofort; Antwort wie bei unbekannter Adresse', async () => {
    await phone.getByRole('button', { name: 'Kalender-Abo Mein Handy widerrufen' }).click();
    await phone.getByRole('alertdialog').or(phone.getByRole('dialog')).getByRole('button', { name: /Widerrufen/ }).click();
    await phone.locator('.calendar-abo li').waitFor({ state: 'detached' });
    const revoked = await fetchFeed(feed);
    const unknown = await fetchFeed(`${base}/api/v1/calendar/${'A'.repeat(43)}.ics`);
    assert(revoked.status === 404 && unknown.status === 404, `HTTP ${revoked.status}/${unknown.status}`);
    assert(await revoked.text() === await unknown.text(), 'Antworten unterscheiden sich');
    return '404, gleiche Antwort';
  });

  // ── Both sizes, both colour schemes ───────────────────────────────────────
  const signedIn = await phone.context().storageState();
  const views = [[DESKTOP, '1440', 'light'], [DESKTOP, '1440', 'dark'], [PHONE, '390', 'light'], [PHONE, '390', 'dark']];
  await Promise.all(views.map(([viewport, label, scheme]) =>
    check(`D13-${label}-${scheme}`, `Ansicht ${label} px, ${scheme === 'dark' ? 'dunkel' : 'hell'}`, async () => {
      const context = await browser.newContext({ viewport, colorScheme: scheme, locale: 'de-DE', storageState: signedIn });
      const view = { context, page: await context.newPage() };
      await view.page.addInitScript(HIDE_DEVTOOLS);
      view.page.on('pageerror', (error) => pageErrors.push(`${label} ${scheme}: ${error.message}`));
      const pages = { dashboard: '/', list: '/ich/dienste', duty: `/ich/dienste/${duty}`, profile: '/profile', plan: `/training/sessions/${duty}/plan` };
      for (const [name, url] of Object.entries(pages)) {
        await view.page.goto(base + url); await settle(view.page, 800);
        await view.page.waitForFunction(() => !/geladen\s?(…|\.\.\.)/.test(document.body.innerText), null, { timeout: 30000 });
        await settle(view.page, 300);
        await noOverflow(view.page);
        await view.page.screenshot({ path: path.join(shots, `view-${name}-${label}-${scheme}.png`) });
      }
      await view.context.close();
      return 'kein Überlauf auf 5 Seiten';
    })));
  await check('D14', 'Keine JavaScript-Fehler während des Laufs', async () => {
    assert(!pageErrors.length, pageErrors.slice(0, 3).join(' | '));
  });

  await browser.close();
  fs.writeFileSync(path.join(shots, 'results.json'), JSON.stringify(results, null, 2));
  const failed = results.filter((r) => !r.ok).length;
  console.log(`\n${results.length - failed}/${results.length} bestanden · Bilder: ${shots}`);
  process.exit(failed ? 1 : 0);
})();
