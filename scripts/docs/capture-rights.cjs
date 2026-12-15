/* Run only against backend/demo.py's isolated database. See handbook/publishing.md.
 * Captures "Benutzer & Rechte": role table, individual rights, "Was darf …?" and the
 * role template editor. Gives the demo account Mira Brandt one role and one individual right. */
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
    // The fixed top bar would cover element screenshots that scroll the page.
    const unpinTopbar = () => page.addStyleTag({content: '.app-topbar { position: absolute !important; }'});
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

    // --- Rollen je Abteilung ------------------------------------------------
    await open('/users', 'Benutzer & Rechte');
    await unpinTopbar();
    await page.locator('.user-list-item', {hasText: 'Mira Brandt'}).click();
    const roles = page.locator('section[aria-labelledby="role-matrix-heading"]');
    await roles.waitFor();
    await settle();
    await page.getByRole('button', {name: 'Betreuer in Jugendfeuerwehr Musterstadt-Mitte anwenden'}).click();
    await page.waitForTimeout(300);
    await shot('rights-roles', roles);
    await roles.getByRole('button', {name: 'Speichern', exact: true}).click();
    await page.getByText('Rollen gespeichert').first().waitFor();
    await settle();

    // --- Einzelrechte -------------------------------------------------------
    await page.getByRole('button', {name: 'Einzelrechte bearbeiten'}).click();
    const dialog = page.locator('.p-dialog');
    await dialog.waitFor();
    await page.selectOption('#individual-scope', {label: 'Nur in Jugendfeuerwehr Musterstadt-Mitte'});
    await dialog.getByRole('button', {name: 'Mitglieder – Ansehen', exact: true}).click();
    await dialog.locator('.p-dialog-content').evaluate(node => { node.scrollTop = 0; });
    await page.waitForTimeout(300);
    await shot('rights-individual', dialog);
    await dialog.getByRole('button', {name: 'Speichern', exact: true}).click();
    await dialog.waitFor({state: 'detached'});
    await page.getByText('Einzelrechte gespeichert').first().waitFor();
    await settle();

    // --- Was darf …? --------------------------------------------------------
    await page.fill('#effective-search', 'Ansehen');
    await page.locator('.p-toast-message').waitFor({state: 'detached', timeout: 10000}).catch(() => {});
    await page.waitForTimeout(400);
    await shot('rights-effective', page.locator('section[aria-labelledby="effective-heading"]'));

    // --- Rollenvorlagen -----------------------------------------------------
    await open('/users?tab=templates', 'Neue Rollenvorlage');
    await page.locator('.list-item', {hasText: 'Betreuer'}).first().click();
    await page.locator('#template-title', {hasText: 'Betreuer'}).waitFor();
    await settle();
    await shot('role-templates');
    await page.locator('#template-rights').scrollIntoViewIfNeeded();
    // Clicking the object name only explains its first right; nothing changes.
    await page.locator('button.object').filter({has: page.locator('.object-name', {hasText: /^\s*Anwesenheit\s*$/})}).first().click();
    await page.waitForTimeout(300);
    await page.locator('#template-rights').evaluate(node => node.scrollIntoView({block: 'start'}));
    await page.evaluate(() => window.scrollBy(0, -80));
    await page.waitForTimeout(300);
    await shot('role-templates-rights');

    const provenancePath = path.join(out, 'provenance.json');
    const provenance = JSON.parse(fs.readFileSync(provenancePath, 'utf8'));
    provenance.rights = {
      captured_on: new Date().toISOString().slice(0, 10),
      source_commit: execFileSync('git', ['rev-parse', 'HEAD'], {encoding: 'utf8'}).trim(),
      script: 'scripts/docs/capture-rights.cjs',
      scope: 'Benutzer & Rechte: role table, individual rights, effective rights, role template editor.',
    };
    fs.writeFileSync(provenancePath, JSON.stringify(provenance, null, 2) + '\n');
  } finally { await browser.close(); }
})().catch(error => {console.error(error.message); process.exitCode = 1;});
