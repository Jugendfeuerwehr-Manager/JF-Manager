/* Run only against backend/demo.py's isolated database. See handbook/publishing.md.
 * Captures people and roles in the settings: role picker, exceptions, "Was darf …?" and one role.
 * Gives the demo account Mira Brandt one role and one individual right. */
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
    await api('GET', '/users/me/');

    // --- Rollen einer Person ------------------------------------------------
    await open('/settings/people', 'Konten, Rollen und Rechte je Person');
    await page.getByRole('link', {name: /Mira Brandt/}).click();
    await page.getByRole('button', {name: 'Rollen in Jugendfeuerwehr Musterstadt-Mitte ändern'}).click();
    const dialog = page.getByRole('dialog');
    await dialog.getByText('Betreuer', {exact: true}).click();
    await dialog.getByText('Das ändert sich für Mira').waitFor();
    await page.mouse.move(0, 0);
    await page.waitForTimeout(500);
    await shot('rights-roles');
    await dialog.getByRole('button', {name: 'Übernehmen'}).click();
    await page.getByText('Rollen gespeichert').first().waitFor();
    await dialog.waitFor({state: 'detached'});
    await settle();

    // --- Ausnahmen ----------------------------------------------------------
    await page.getByRole('button', {name: 'Ausnahmen bearbeiten'}).click();
    await dialog.waitFor();
    await dialog.getByRole('combobox').first().click();
    await page.getByRole('option', {name: /Musterstadt-Mitte/}).click();
    await dialog.getByRole('button', {name: /^Mitglieder/}).click();
    await dialog.getByRole('group', {name: 'Rechte für Mitglieder', exact: true}).getByRole('button', {name: 'Ansehen'}).click();
    await page.mouse.move(0, 0);
    await page.waitForTimeout(500);
    await shot('rights-individual', dialog);
    await dialog.getByRole('button', {name: 'Speichern', exact: true}).click();
    await dialog.waitFor({state: 'detached'});
    await settle();

    // --- Was darf …? --------------------------------------------------------
    const effective = page.getByRole('region', {name: 'Was darf Mira?'});
    await effective.getByRole('button', {name: 'Jugendfeuerwehr Musterstadt-Mitte', exact: true}).click();
    await page.locator('.p-toast-message').waitFor({state: 'detached', timeout: 10000}).catch(() => {});
    await page.waitForTimeout(400);
    await shot('rights-effective');

    // --- Rollen -------------------------------------------------------------
    await open('/settings/roles', 'Neue Rolle');
    await page.getByRole('link', {name: /^Betreuer/}).click();
    await page.getByRole('heading', {name: 'Betreuer', exact: true}).waitFor();
    await settle();
    await shot('role-templates');
    await page.getByRole('button', {name: /^Mitglieder/}).click();
    await page.getByRole('heading', {name: 'Was die Rolle erlaubt'}).evaluate(node => node.scrollIntoView({block: 'start'}));
    await page.evaluate(() => window.scrollBy(0, -100));
    await page.waitForTimeout(400);
    await shot('role-templates-rights');

    const provenancePath = path.join(out, 'provenance.json');
    const provenance = JSON.parse(fs.readFileSync(provenancePath, 'utf8'));
    provenance.rights = {
      captured_on: new Date().toISOString().slice(0, 10),
      source_commit: execFileSync('git', ['rev-parse', 'HEAD'], {encoding: 'utf8'}).trim(),
      script: 'scripts/docs/capture-rights.cjs',
      scope: 'Settings: roles of a person, exceptions, effective rights, one role.',
    };
    fs.writeFileSync(provenancePath, JSON.stringify(provenance, null, 2) + '\n');
  } finally { await browser.close(); }
})().catch(error => {console.error(error.message); process.exitCode = 1;});
