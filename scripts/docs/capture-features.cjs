/* Run only against backend/demo.py's isolated database. See handbook/publishing.md.
 * Captures stocktaking (Inventur), leave, DJF card, membership history and annual report.
 * Creates one open stocktaking in the demo database; run it on a fresh demo. */
const fs = require('node:fs');
const path = require('node:path');
const { execFileSync } = require('node:child_process');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const demoDir = process.env.JF_SCREENSHOT_DEMO_DIR;
if (!demoDir || !path.basename(demoDir).startsWith('jf-manager-demo-')) {
  throw new Error('JF_SCREENSHOT_DEMO_DIR must be the temporary directory created by demo.py.');
}
const env = Object.fromEntries(fs.readFileSync(path.join(demoDir, 'demo.env'), 'utf8')
  .trim().split('\n').map(line => [line.slice(0, line.indexOf('=')), line.slice(line.indexOf('=') + 1)]));
if (env.DJANGO_SETTINGS_MODULE !== 'jf_manager_backend.demo_settings' ||
    path.resolve(env.JF_DEMO_DATABASE) !== path.join(path.resolve(demoDir), 'demo.sqlite3')) {
  throw new Error('Refusing non-isolated database.');
}
const base = process.env.JF_SCREENSHOT_URL || 'http://127.0.0.1:5174';
if (!['localhost', '127.0.0.1'].includes(new URL(base).hostname)) throw new Error('Local demo only.');
const out = path.resolve('docs/handbook/images');
const HIDE_DEVTOOLS = `addEventListener('DOMContentLoaded', () => {
  const style = document.createElement('style');
  style.textContent = '[id*="vue-devtools"], [class*="vue-devtools"] { display: none !important; }';
  document.head.append(style);
});`;
const login = JSON.parse(fs.readFileSync(path.join(demoDir, 'login.json'), 'utf8'));
const DESKTOP = {width: 1440, height: 1000};
const MOBILE = {width: 390, height: 844};

(async () => {
  const browser = await chromium.launch({headless: true,
    ...(process.env.CHROME_PATH ? {executablePath: process.env.CHROME_PATH} : {})});
  try {
    const context = await browser.newContext({viewport: DESKTOP, deviceScaleFactor: 1});
    const page = await context.newPage();
    await page.addInitScript(HIDE_DEVTOOLS);
    const settle = async () => {
      await page.waitForTimeout(1400); // settle asynchronous tables and fonts
      if (/konnte[n]? nicht geladen|Netzwerkfehler/.test(await page.locator('body').innerText())) {
        console.error((await page.locator('body').innerText()).slice(0, 4000));
        throw new Error('Page contains a load error: ' + page.url());
      }
    };
    const open = async (route, text) => {
      await page.goto(base + route);
      await page.getByText(text, {exact: false}).first().waitFor().catch(async error => {
        console.error((await page.locator('body').innerText()).slice(0, 3500));
        throw error;
      });
      await settle();
    };
    const shot = async (name, locator) => {
      await (locator ?? page).screenshot({path: path.join(out, name + '.png')});
      console.log('Captured ' + name);
    };
    const csrf = async () => (await context.cookies()).find(c => c.name === 'csrftoken')?.value;
    const api = async (method, route, data) => {
      const response = await page.request.fetch(base + '/api/v1' + route, {
        method, data, headers: {'X-CSRFToken': await csrf(), Referer: base + '/'},
      });
      if (!response.ok()) throw new Error(`${method} ${route}: ${response.status()} ${await response.text()}`);
      return response.json();
    };

    await page.goto(base + '/login');
    await page.fill('#username', login.username);
    await page.fill('#password', login.password);
    await page.getByRole('button', {name: 'Anmelden', exact: true}).click();
    await page.locator('#mfa-code').waitFor();
    const code = execFileSync(process.env.JF_DEMO_PYTHON || 'python', ['manage.py', 'demo_totp', 'admin'], {
      cwd: path.resolve('backend'), env: {...process.env, ...env}, encoding: 'utf8'
    }).trim().split(/\s+/).pop();
    await page.fill('#mfa-code', code);
    await page.getByRole('button', {name: 'Bestätigen', exact: true}).click();
    await page.waitForURL(base + '/');
    const user = await api('GET', '/users/me/');
    const department = user.favorite_department;

    // --- Inventur ---------------------------------------------------------
    const count = await api('POST', '/inventory/stock-counts/', {title: 'Herbstinventur Kleiderkammer', department});
    await open('/inventur', 'Herbstinventur');
    await shot('stocktaking-list');

    await page.setViewportSize(MOBILE);
    await open(`/inventur/${count.id}`, 'Herbstinventur');
    await shot('stocktaking-overview');
    const detail = await api('GET', `/inventory/stock-counts/${count.id}/`);
    const area = [...detail.areas].sort((a, b) => b.positions - a.positions)[0];
    // Pre-count every article but the first one (counted on screen below), with one shortage,
    // so the finish screen shows a realistic mix instead of only missing positions.
    const revealed = await api('GET', `/inventory/stock-counts/${count.id}/positions/?location=${area.location}&reveal=1&limit=1000`);
    const names = [...new Set(revealed.results.map(p => p.item_name))].sort((a, b) => a.localeCompare(b, 'de'));
    const preCounted = revealed.results.filter(p => p.item_name !== names[0]);
    const shortage = preCounted.findLast(p => p.expected >= 2);
    for (const position of preCounted) {
      const quantity = position === shortage ? position.expected - 2 : Math.max(position.expected, 0);
      await api('POST', `/inventory/stock-counts/${count.id}/record/`, {
        location: area.location, item: position.item_variant ? null : position.item,
        item_variant: position.item_variant, quantity, key: `docs-${position.key}`,
      });
    }
    await open(`/inventur/${count.id}/ort/${area.id}`, area.location_name);
    await page.locator('.size-stepper__plus').first().waitFor();
    const tiles = page.locator('.size-stepper__plus');
    for (let i = 0; i < 3; i++) await tiles.nth(0).click();
    for (let i = 0; i < 2; i++) await tiles.nth(1).click();
    await page.getByRole('button', {name: 'Menge eingeben'}).click();
    for (const digit of ['1', '2']) await page.locator('.pad__key', {hasText: new RegExp(`^${digit}$`)}).click();
    await page.waitForTimeout(400);
    await shot('stocktaking-pad');
    await page.getByRole('button', {name: 'Setzen', exact: true}).click();
    await settle();
    await shot('stocktaking-area');
    await page.getByRole('button', {name: 'Fertig', exact: true}).click();
    await page.waitForURL(/abgleich/);
    await settle();
    await shot('stocktaking-finish');

    await page.setViewportSize(DESKTOP);
    await open(`/inventur/${count.id}/zaehlplatz`, 'Zählplatz');
    for (const value of ['4', '2', '6']) {
      await page.keyboard.type(value);
      await page.keyboard.press('Enter');
    }
    await settle();
    await shot('stocktaking-desk');
    await open(`/inventur/${count.id}/pruefung`, 'Prüfen');
    await page.getByRole('button', {name: 'Alle Abweichungen', exact: true}).click();
    await settle();
    await shot('stocktaking-review');
    await open(`/inventur/${count.id}/drucken`, 'Etiketten');
    await shot('stocktaking-labels');

    // --- Mitglieder: Austritt, Ausweis, Mitgliedschaft --------------------
    const members = await api('GET', `/members/?department=${department}&limit=50`);
    const member = members.results.find(m => !m.left_at && !m.anonymized_at);
    if (!member) throw new Error('No active demo member.');
    await open(`/members/${member.id}`, member.lastname ?? member.name ?? 'Mitglied');
    const actions = async label => {
      await page.getByRole('button', {name: 'Weitere Aktionen'}).click();
      await page.getByRole('menuitem', {name: label}).click();
      await page.locator('.p-dialog').waitFor();
      await settle();
    };
    await actions('DJF-Ausweis drucken');
    await shot('member-idcard', page.locator('.p-dialog'));
    await page.keyboard.press('Escape');
    await page.waitForTimeout(400);
    // Record a leave with a reason (demo data only), so the membership history has an entry.
    await actions('Austritt erfassen');
    await page.locator('.p-dialog .p-select', {hasText: 'Grund wählen'}).click();
    await page.getByRole('option').first().click();
    await page.waitForTimeout(300);
    await shot('member-leave', page.locator('.p-dialog'));
    await page.locator('.p-dialog').getByRole('button', {name: 'Austritt erfassen'}).click();
    await page.locator('.p-dialog').waitFor({state: 'detached'});
    await page.getByRole('tab', {name: /Mitgliedschaft/}).click();
    await settle();
    await shot('member-membership', page.locator('.p-tabs').first());

    await open('/mitglieder/jahresmeldung', 'Jahresmeldung');
    await shot('annual-report');
    await page.getByRole('navigation', {name: 'Bereiche der Jahresmeldung'}).getByRole('button', {name: 'Dienste zuordnen'}).click();
    await page.getByText('Nur offene zeigen').click();
    await settle();
    await shot('annual-report-services');
    await open('/servicebook/create', 'Ausbildungskalender');
    await shot('service-training', page.locator('.action-bar'));

    const provenancePath = path.join(out, 'provenance.json');
    const provenance = JSON.parse(fs.readFileSync(provenancePath, 'utf8'));
    provenance.features = {
      captured_on: new Date().toISOString().slice(0, 10),
      source_commit: execFileSync('git', ['rev-parse', 'HEAD'], {encoding: 'utf8'}).trim(),
      script: 'scripts/docs/capture-features.cjs',
      scope: 'Stocktaking, leave, DJF card, membership history, annual report, service with training session.',
    };
    fs.writeFileSync(provenancePath, JSON.stringify(provenance, null, 2) + '\n');
  } finally { await browser.close(); }
})().catch(error => {console.error(error.message); process.exitCode = 1;});
