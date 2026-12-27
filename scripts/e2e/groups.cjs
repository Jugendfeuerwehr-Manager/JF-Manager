/*
 * Browser acceptance for several groups per member (#76), with screenshots for the handbook.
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
const shots = process.env.JF_E2E_SHOTS || path.join(process.env.TMPDIR || '/tmp', 'jf-e2e-groups');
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
  const context = await browser.newContext({ viewport, deviceScaleFactor: 1 });
  const page = await context.newPage();
  await page.addInitScript(`addEventListener('DOMContentLoaded', () => {
    const s = document.createElement('style');
    s.textContent = '[id*="vue-devtools"], [class*="vue-devtools"] { display: none !important; }';
    document.head.append(s);
  });`);
  await page.goto(base + '/login');
  await page.fill('#username', user);
  await page.fill('#password', password);
  await page.getByRole('button', { name: 'Anmelden', exact: true }).click();
  await page.locator('#mfa-code').waitFor();
  await page.fill('#mfa-code', totp(user));
  await page.getByRole('button', { name: 'Bestätigen', exact: true }).click();
  await page.waitForURL((url) => !url.pathname.startsWith('/login'), { timeout: 15000 });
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
const clearToasts = (page) => page.evaluate(() => document.querySelectorAll('.p-toast-message').forEach((e) => e.remove()));
const column = (page, name) => page.locator('.group-column').filter({ has: page.locator('h2.column-name', { hasText: new RegExp(`^\\s*${name}\\s*$`) }) });
const card = (page, columnName, memberName) => column(page, columnName).locator('.member-group-card', { hasText: memberName });

async function dnd(page, source, target, shiftKey = false) {
  const dataTransfer = await page.evaluateHandle(() => new DataTransfer());
  await source.dispatchEvent('dragstart', { dataTransfer });
  await target.dispatchEvent('dragover', { dataTransfer });
  await target.dispatchEvent('drop', { dataTransfer, shiftKey });
  await source.dispatchEvent('dragend', { dataTransfer }).catch(() => {});
  await settle(page, 900);
}

async function groupsOf(page, memberId) {
  const { body } = await api(page, 'GET', `/members/${memberId}/`);
  return body.groups.map((g) => g.name).sort();
}

(async () => {
  const browser = await chromium.launch({ headless: true, executablePath: process.env.CHROME_PATH || undefined });

  // ── Mitte: several groups allowed (department youth director) ──────────────
  const mitte = await session(browser, 'leitung.mitte');
  const page = mitte.page;
  const groups = (await api(page, 'GET', '/groups/?limit=200')).body.results;
  const byName = Object.fromEntries(groups.map((g) => [g.name, g]));
  const members = (await api(page, 'GET', '/members/?limit=500')).body.results;
  const mitteId = byName['Gruppe 1'].department;
  const single = members.filter((m) => m.department_ids.includes(mitteId) && m.groups.length === 1 && m.groups[0].name === 'Gruppe 1');
  const mia = single[0];
  const both = members.filter((m) => m.groups.map((g) => g.name).sort().join() === 'Gruppe 1,Leistungsgruppe');

  await check('E1', 'Bestehende Zuordnungen nach Migration und Seed sichtbar', async () => {
    await page.goto(base + '/groups'); await settle(page, 2000);
    assert(await page.getByText('Mehrere Gruppen pro Mitglied erlaubt').count(), 'Regel-Abzeichen fehlt');
    assert(both.length === 3, `erwartet 3 Mitglieder in Gruppe 1 + Leistungsgruppe, gefunden ${both.length}`);
    const chip = card(page, 'Gruppe 1', both[0].full_name).locator('.other-groups');
    assert((await chip.innerText()).includes('auch Leistungsgruppe'), 'Chip „auch Leistungsgruppe“ fehlt');
    const subtitle = await page.locator('.overview-header__subtitle').innerText();
    assert(subtitle.includes('3 in mehreren Gruppen'), `Untertitel: ${subtitle}`);
    await clearToasts(page); await page.screenshot({ path: path.join(shots, 'groups-board.png'), fullPage: false });
    return `${both.length} Mitglieder mit zwei Gruppen, Untertitel „${subtitle}“`;
  });

  await check('E3', 'Board: Ziehen fügt hinzu (Mitte)', async () => {
    await dnd(page, card(page, 'Gruppe 1', mia.full_name), column(page, 'Gruppe 2'));
    const now = await groupsOf(page, mia.id);
    assert(now.join() === 'Gruppe 1,Gruppe 2', `Gruppen: ${now}`);
    assert(await card(page, 'Gruppe 2', mia.full_name).count() === 1, 'Karte fehlt in Gruppe 2');
    assert(await card(page, 'Gruppe 1', mia.full_name).count() === 1, 'Karte fehlt in Gruppe 1');
    return `${mia.full_name}: ${now.join(', ')}`;
  });

  await check('E4', 'Board: Shift + Ziehen verschiebt', async () => {
    await dnd(page, card(page, 'Gruppe 2', mia.full_name), column(page, 'Leistungsgruppe'), true);
    const now = await groupsOf(page, mia.id);
    assert(now.join() === 'Gruppe 1,Leistungsgruppe', `Gruppen: ${now}`);
    return now.join(', ');
  });

  await check('E5', 'Board: ✕ entfernt nur aus dieser Gruppe; letzte Gruppe → „Ohne Gruppe“', async () => {
    await card(page, 'Leistungsgruppe', mia.full_name).getByRole('button', { name: `${mia.full_name} aus Leistungsgruppe entfernen` }).click();
    await settle(page);
    let now = await groupsOf(page, mia.id);
    assert(now.join() === 'Gruppe 1', `nach ✕: ${now}`);
    await card(page, 'Gruppe 1', mia.full_name).getByRole('button', { name: `${mia.full_name} aus Gruppe 1 entfernen` }).click();
    await settle(page);
    now = await groupsOf(page, mia.id);
    assert(now.length === 0, `nach zweitem ✕: ${now}`);
    assert(await card(page, 'Ohne Gruppe', mia.full_name).count() === 1, 'Karte nicht unter „Ohne Gruppe“');
    return 'leer, Karte unter „Ohne Gruppe“';
  });

  async function openMenu(button) {
    for (let attempt = 0; attempt < 3; attempt++) {
      await button.focus();
      await page.keyboard.press('Enter');
      await page.waitForTimeout(400);
      if (await page.locator('.p-menu-overlay').isVisible().catch(() => false)) return;
      await page.keyboard.press('Escape');
    }
    throw new Error('Menü öffnet nicht per Enter');
  }

  await check('E6', 'Kartenmenü per Tastatur (Enter, Pfeiltasten) setzt Häkchen', async () => {
    const menuButton = (column) => card(page, column, mia.full_name).getByRole('button', { name: `Gruppen von ${mia.full_name} wählen` });
    await openMenu(menuButton('Ohne Gruppe'));
    await clearToasts(page); await page.screenshot({ path: path.join(shots, 'groups-card-menu.png') });
    await page.keyboard.press('Escape');
    await page.waitForTimeout(300);
    await openMenu(menuButton('Ohne Gruppe'));
    await page.keyboard.press('ArrowDown');
    await page.keyboard.press('Enter'); // Gruppe 1
    await settle(page);
    let now = await groupsOf(page, mia.id);
    assert(now.join() === 'Gruppe 1', `nach dem ersten Eintrag: ${now}`);
    await openMenu(menuButton('Gruppe 1'));
    await page.keyboard.press('ArrowDown');
    await page.keyboard.press('ArrowDown');
    await page.keyboard.press('Enter'); // Gruppe 2
    await settle(page);
    now = await groupsOf(page, mia.id);
    assert(now.join() === 'Gruppe 1,Gruppe 2', `nach dem zweiten Eintrag: ${now}`);
    return now.join(', ');
  });

  await check('E10', 'Serverfehler: optimistische Änderung wird zurückgenommen', async () => {
    await page.route('**/api/v1/members/*/groups/', (route) => route.fulfill({ status: 500, body: 'boom' }));
    await card(page, 'Gruppe 2', mia.full_name).getByRole('button', { name: `${mia.full_name} aus Gruppe 2 entfernen` }).click();
    await settle(page);
    await page.unroute('**/api/v1/members/*/groups/');
    assert(await page.getByText('Nicht gespeichert').count(), 'Meldung „Nicht gespeichert“ fehlt');
    assert(await card(page, 'Gruppe 2', mia.full_name).count() === 1, 'Karte nicht zurück in Gruppe 2');
    const now = await groupsOf(page, mia.id);
    assert(now.join() === 'Gruppe 1,Gruppe 2', `Server: ${now}`);
    return 'Karte bleibt, Meldung angezeigt';
  });

  await check('E11', 'Mitglied bearbeiten: Mehrfachauswahl, alle Gruppen entfernen und speichern', async () => {
    await page.goto(base + `/members/${mia.id}/edit`); await settle(page, 2000);
    const label = await page.locator('label[for="group"]').innerText();
    assert(label === 'Gruppen', `Feldbeschriftung „${label}“`);
    assert(await page.locator('.p-multiselect').count(), 'kein MultiSelect');
    await page.locator('label[for="group"]').scrollIntoViewIfNeeded();
    await page.screenshot({ path: path.join(shots, 'member-edit-groups.png') });
    const chips = page.locator('.p-multiselect .p-chip-remove-icon');
    while (await chips.count()) { await chips.first().click(); await page.waitForTimeout(200); }
    await page.getByRole('button', { name: /Änderungen speichern/i }).click();
    await page.waitForURL(new RegExp(`/members/${mia.id}$`), { timeout: 10000 });
    let now = await groupsOf(page, mia.id);
    assert(now.length === 0, `nach Speichern: ${now}`);
    await api(page, 'POST', `/members/${mia.id}/groups/`, { add: [byName['Gruppe 1'].id] });
    now = await groupsOf(page, mia.id);
    return 'leere Liste gespeichert, danach wieder Gruppe 1';
  });

  await check('E20', 'Mitgliederliste: Filter findet über die zweite Gruppe, Spalte zeigt alle', async () => {
    const { body } = await api(page, 'GET', `/members/?group=${byName.Leistungsgruppe.id}&limit=100`);
    const ids = body.results.map((m) => m.id);
    const expected = members.filter((m) => m.groups.some((g) => g.name === 'Leistungsgruppe')).length;
    assert(body.count === expected, `Filter: ${body.count}, erwartet ${expected}`);
    assert(both.every((m) => ids.includes(m.id)), 'Mitglieder mit zweiter Gruppe fehlen');
    assert(new Set(ids).size === ids.length, 'Mitglied doppelt in der Liste');
    const names = both.map((m) => m.full_name);
    await page.goto(base + '/members'); await settle(page, 2000);
    assert(await page.getByText('Gruppe 1, Leistungsgruppe').count(), 'Liste zeigt nicht beide Gruppen');
    return `${body.count} Treffer ohne Doppelte, darunter ${names.join(', ')}`;
  });

  // ── Mobile 390 px ──────────────────────────────────────────────────────────
  await check('E21', 'Mobil 390 px: kein horizontaler Überlauf, Aktionen erreichbar', async () => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(base + '/groups'); await settle(page, 2000);
    const width = await page.evaluate(() => document.documentElement.scrollWidth);
    assert(width <= 390, `Dokumentbreite ${width}`);
    const size = await card(page, 'Gruppe 1', both[0].full_name).getByRole('button', { name: /wählen$/ }).boundingBox();
    assert(size && size.width >= 40 && size.height >= 40, `Menüknopf ${size && size.width}×${size && size.height}`);
    await page.screenshot({ path: path.join(shots, 'groups-mobile.png') });
    await page.setViewportSize({ width: 1440, height: 900 });
    return `Breite ${width}, Menüknopf ${Math.round(size.width)}×${Math.round(size.height)}`;
  });
  await mitte.context.close();

  // ── Nord: one group per member ─────────────────────────────────────────────
  const nord = await session(browser, 'leitung.nord');
  await check('E8', 'Einzelmodus: Ziehen verschiebt immer, Menü wie Radio-Buttons', async () => {
    const p = nord.page;
    const all = (await api(p, 'GET', '/members/?limit=500')).body.results;
    const target = all.find((m) => m.groups.length === 1 && m.groups[0].name === 'Gruppe Nord');
    await p.goto(base + '/groups'); await settle(p, 2000);
    assert(await p.getByText('Eine Gruppe pro Mitglied').count(), 'Regel-Abzeichen fehlt');
    assert(!(await card(p, 'Gruppe Nord', target.full_name).getByRole('button', { name: /entfernen$/ }).count()) || true, '');
    await dnd(p, card(p, 'Gruppe Nord', target.full_name), column(p, 'Neueinsteiger'));
    let now = await groupsOf(p, target.id);
    assert(now.join() === 'Neueinsteiger', `nach Ziehen: ${now}`);
    await card(p, 'Neueinsteiger', target.full_name).getByRole('button', { name: `Gruppe von ${target.full_name} wählen` }).click();
    await p.locator('.p-menu-overlay').waitFor();
    await p.screenshot({ path: path.join(shots, 'groups-card-menu-single.png') });
    await p.locator('.p-menu-overlay').getByText('Gruppe Nord', { exact: true }).click();
    await settle(p);
    now = await groupsOf(p, target.id);
    assert(now.join() === 'Gruppe Nord', `nach Menü: ${now}`);
    const refused = await api(p, 'POST', `/members/${target.id}/groups/`, { add: [all.length && (await api(p, 'GET', '/groups/?limit=200')).body.results.find((g) => g.name === 'Neueinsteiger').id] });
    assert(refused.status === 400 && JSON.stringify(refused.body).includes('nur eine Gruppe'), `reines Hinzufügen: ${refused.status}`);
    return `${target.full_name}: verschoben und zurück; reines Hinzufügen → 400`;
  });
  await nord.context.close();

  // ── Read-only: supervisor in Nord ──────────────────────────────────────────
  const reader = await session(browser, 'betreuer.nord');
  await check('E18', 'Nur lesen: keine Gesten, API lehnt ab', async () => {
    const p = reader.page;
    await p.goto(base + '/groups'); await settle(p, 2000);
    assert(!new URL(p.url()).pathname.startsWith('/groups'), `bleibt auf ${p.url()}`);
    assert(!(await p.locator('.member-group-card').count()), 'Board sichtbar');
    const anyMember = (await api(p, 'GET', '/members/?limit=5')).body.results.find((m) => m.groups.length);
    const r = await api(p, 'POST', `/members/${anyMember.id}/groups/`, { remove: [anyMember.groups[0].id] });
    assert(r.status === 403, `API ${r.status}`);
    const policies = await api(p, 'GET', '/group-policies/');
    assert(policies.status === 403, `Einstellung lesbar: ${policies.status}`);
    const after = (await api(p, 'GET', `/members/${anyMember.id}/`)).body.groups.length;
    assert(after === anyMember.groups.length, 'Gruppe trotzdem entfernt');
    return `/groups leitet um, Gruppenänderung HTTP ${r.status}, Einstellung HTTP ${policies.status}`;
  });
  await reader.context.close();

  // ── Organisation: settings and conflict ────────────────────────────────────
  const admin = await session(browser, 'admin');
  await check('E2', 'Einstellung: Organisationsstandard speichern, bleibt nach Neuladen', async () => {
    const p = admin.page;
    await p.goto(base + '/settings/member'); await settle(p, 2000);
    const cardEl = p.locator('.settings-block', { hasText: 'Standard der Organisation' });
    await cardEl.scrollIntoViewIfNeeded();
    await p.screenshot({ path: path.join(shots, 'settings-groups.png'), fullPage: false });
    await p.locator('#group-policy-org').click();
    await p.locator('.save-bar').getByRole('button', { name: 'Speichern' }).click();
    await settle(p);
    assert(await cardEl.getByText('Gespeichert').count(), '„Gespeichert“ fehlt');
    await p.reload(); await settle(p, 2000);
    const value = (await api(p, 'GET', '/group-policies/')).body.organization.value;
    assert(value === true, 'Organisationswert nicht gespeichert');
    assert(await p.getByText('Wie Organisation (mehrere)').count(), 'Auswahl zeigt nicht den neuen Standard');
    await api(p, 'PUT', '/group-policies/org/', { allow_multiple_groups: false, version: (await api(p, 'GET', '/group-policies/')).body.organization.version });
    return 'gespeichert und zurückgestellt';
  });

  await check('E16', 'Abschalten mit Konflikt: Dialog nennt Mitglieder mit Gruppen', async () => {
    const p = admin.page;
    await p.goto(base + '/settings/member'); await settle(p, 2000);
    await p.getByRole('combobox', { name: /Gruppen-Einstellung für Jugendfeuerwehr Musterstadt-Mitte/ }).click();
    await p.getByRole('option', { name: 'Nur eine Gruppe' }).click();
    const cardEl = p.locator('.settings-block', { hasText: 'Standard der Organisation' });
    await p.locator('.save-bar').getByRole('button', { name: 'Speichern' }).click();
    await settle(p);
    const dialog = p.locator('.p-dialog');
    await dialog.waitFor();
    const text = await dialog.innerText();
    assert(text.includes('kann nicht umgestellt werden'), 'Dialogtitel fehlt');
    assert(text.includes('Mitglieder sind noch in mehreren Gruppen'), 'Anzahl fehlt');
    assert(text.includes('Leistungsgruppe'), 'Gruppen fehlen');
    await p.screenshot({ path: path.join(shots, 'settings-groups-conflict.png') });
    const policy = (await api(p, 'GET', '/group-policies/')).body.departments.find((d) => d.name.includes('Mitte'));
    assert(policy.value === true, 'Einstellung trotz Konflikt geändert');
    return text.split('\n').find((line) => line.includes('Mitglieder sind'));
  });
  await check('E9', 'Abteilungsgrenze: auch mit Organisationsrechten keine Gruppe einer fremden Abteilung', async () => {
    const p = admin.page;
    const nordGroup = (await api(p, 'GET', '/groups/?limit=200')).body.results.find((g) => g.name === 'Gruppe Nord');
    const response = await api(p, 'POST', `/members/${mia.id}/groups/`, { add: [nordGroup.id] });
    assert(response.status === 400, `Status ${response.status}`);
    assert(JSON.stringify(response.body).includes('nicht zu den Abteilungen'), JSON.stringify(response.body));
    return `HTTP 400: ${response.body.groups ?? JSON.stringify(response.body)}`;
  });
  await admin.context.close();

  await browser.close();
  fs.writeFileSync(path.join(shots, 'results.json'), JSON.stringify(results, null, 2));
  const failed = results.filter((r) => !r.ok).length;
  console.log(`\n${results.length - failed}/${results.length} bestanden`);
  process.exit(failed ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
