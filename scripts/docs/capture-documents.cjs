/* Run only against backend/demo.py's isolated database. See handbook/publishing.md.
 * Captures "Urkunden und Serienbriefe" (#71): selection, dialogs, templates and placeholders, and
 * composes template and result pictures from scripts/docs/render_document_examples.py.
 * Shows the templates of seed_demo and uploads none. Needs LibreOffice and pdftoppm. */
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
const python = process.env.JF_DEMO_PYTHON || 'python';
const out = path.resolve('docs/handbook/images');
const backend = path.resolve('backend');
const examples = path.join(demoDir, 'document-examples');
const HIDE_DEVTOOLS = `addEventListener('DOMContentLoaded', () => {
  const style = document.createElement('style');
  style.textContent = '[id*="vue-devtools"], [class*="vue-devtools"] { display: none !important; }';
  document.head.append(style);
});`;
const { password } = JSON.parse(fs.readFileSync(path.join(demoDir, 'login.json'), 'utf8'));
const USER = 'leitung.mitte';

const image = (name) => `data:image/png;base64,${fs.readFileSync(path.join(examples, name)).toString('base64')}`;
const STYLE = `<style>
  * { box-sizing: border-box; } body { margin: 0; font: 16px/1.4 Inter, "Liberation Sans", sans-serif; color: #111827; }
  main { display: flex; align-items: flex-start; gap: 20px; width: max-content; padding: 24px; background: #f3f4f6; }
  figure { margin: 0; } figcaption { margin-bottom: 8px; font-weight: 700; }
  .page { overflow: hidden; border: 1px solid #d1d5db; border-radius: 6px; background: #fff; }
  .page img { display: block; width: 100%; } .arrow { align-self: center; font-size: 34px; color: #b91c1c; }
  .step { width: 270px; } .step .page { display: grid; place-items: center; height: 250px; padding: 16px; }
  .crop { width: 150px; height: 200px; background-repeat: no-repeat; }
  .alt { width: 100%; } .alt b { display: block; margin-bottom: 6px; font-size: 14px; }
  .alt div { padding: 10px; border: 1px solid #9ca3af; border-radius: 4px; font: 18px monospace; }
  .step p { margin: 8px 0 0; font-size: 14px; color: #4b5563; }
</style>`;
const page = (title, name, width, height) =>
  `<figure><figcaption>${title}</figcaption><div class="page" style="width:${width}px;height:${height}px"><img src="${image(name)}"></div></figure>`;
const ARROW = '<div class="arrow">→</div>';
// The photo on the example slide: 29.7 x 21 cm, picture at 24 / 2.5 cm, 3.3 x 4.4 cm.
const crop = (name) => {
  const scale = 150 / 3.3;
  return `<div class="crop" style="background-image:url(${image(name)});background-size:${29.7 * scale}px ${21 * scale}px;background-position:${-24 * scale}px ${-2.5 * scale}px"></div>`;
};
const step = (title, content, text) => `<figure class="step"><figcaption>${title}</figcaption><div class="page">${content}</div><p>${text}</p></figure>`;

(async () => {
  execFileSync(python, ['scripts/docs/render_document_examples.py', examples], { stdio: 'ignore', timeout: 180000 });
  const browser = await chromium.launch({ headless: true, args: ['--lang=de-DE'], env: { ...process.env, LANGUAGE: 'de' },
    ...(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {}) });
  try {
    const context = await browser.newContext({ viewport: { width: 1280, height: 860 }, deviceScaleFactor: 2, locale: 'de-DE' });
    const app = await context.newPage();
    await app.addInitScript(HIDE_DEVTOOLS);
    const shot = (name, target = app, options = {}) => target.screenshot({ path: path.join(out, `${name}.png`), ...options });

    await app.goto(base + '/login');
    await app.fill('#username', USER);
    await app.fill('#password', password);
    await app.getByRole('button', { name: 'Anmelden', exact: true }).click();
    await app.locator('#mfa-code').waitFor();
    const code = execFileSync(python, ['manage.py', 'demo_totp', USER], { cwd: backend, env: { ...process.env, ...env }, encoding: 'utf8' });
    await app.fill('#mfa-code', code.trim().split(/\s+/).pop());
    await app.getByRole('button', { name: 'Bestätigen', exact: true }).click();
    await app.waitForURL((url) => !url.pathname.startsWith('/login'));
    await app.waitForTimeout(1200);
    const later = app.getByRole('button', { name: 'Später entscheiden' });
    if (await later.count()) await later.click();

    // --- Vorlagen -----------------------------------------------------------
    await app.goto(base + '/members/document-templates');
    const broken = path.join(examples, 'Urkunde Jugendflamme.docx');
    execFileSync(python, ['-c', 'import sys,docx;d=docx.Document();d.add_paragraph("{{ Vorname }}");d.save(sys.argv[1])', broken]);
    await app.getByRole('button', { name: 'Vorlage hochladen' }).click();
    await app.setInputFiles('#template-file', broken);
    await app.getByRole('button', { name: 'Hochladen', exact: true }).click();
    await app.getByText('Meintest du „vorname“?').waitFor();
    await app.waitForTimeout(400);
    await shot('document-upload-error', app.locator('.p-dialog'));
    await app.getByRole('button', { name: 'Abbrechen' }).click();
    await app.locator('.p-dialog').waitFor({ state: 'detached' });
    await app.locator('.templates__row', { hasText: 'Urkunde Ausbildung' }).waitFor();
    await app.waitForTimeout(500);
    await shot('document-templates');
    await app.locator('.placeholders summary', { hasText: 'Ausgeliehenes Material' }).click();
    // Tall enough that the sticky page header stays out of the picture.
    await app.setViewportSize({ width: 1280, height: 2200 });
    await app.waitForTimeout(300);
    await shot('document-placeholders', app.locator('.placeholders__group', { hasText: 'Listen und Tabellen' }));
    await app.setViewportSize({ width: 1280, height: 860 });

    // --- Dokument erstellen ---------------------------------------------------
    await app.goto(base + '/members');
    const rows = app.locator('.p-datatable-tbody > tr');
    await rows.nth(3).waitFor();
    for (const index of [0, 1, 3]) await rows.nth(index).locator('input[type=checkbox]').check();
    await app.getByText('3 Mitglieder ausgewählt').waitFor();
    await app.evaluate(() => window.scrollTo(0, 0));
    await app.mouse.move(0, 0);
    await app.waitForTimeout(800);
    await shot('document-select');
    await app.getByRole('button', { name: 'Dokument erstellen' }).first().click();
    await app.locator('#document-generate .p-select').click();
    await app.getByRole('option', { name: 'Urkunde Ausbildung' }).click();
    await app.waitForTimeout(500);
    await shot('document-generate', app.locator('.p-dialog'));

    await app.getByRole('button', { name: 'Weiter' }).click();
    await app.locator('#custom-jahr').fill('2026');
    await app.getByRole('button', { name: 'Je Mitglied' }).nth(1).click();
    const texts = ['Danke für deine Hilfe beim Zeltlager.', 'Danke für deinen Einsatz beim Umwelttag.', 'Danke für ein starkes erstes Jahr.'];
    for (const [row, text] of texts.entries()) await app.locator(`[data-cell="${row}-0"]`).fill(text);
    await app.mouse.move(0, 0);
    await app.waitForTimeout(400);
    await shot('document-entries', app.locator('.p-dialog'));

    // Shown with a made-up answer: the demo keeps its templates.
    await app.route('**/api/v1/document-templates/**', (route) => route.request().method() !== 'POST' ? route.continue() : route.fulfill({
      status: 201,
      json: { id: 9999, name: 'Urkunde Wettbewerb', description: '', department: 1, original_filename: 'Urkunde Wettbewerb.docx', is_active: true,
        updated_at: new Date().toISOString(), can_change: true, can_delete: true,
        custom_fields: [{ key: 'jahr', similar: '' }, { key: 'platzierung', similar: '' }, { key: 'vornahme', similar: 'vorname' }] },
    }));
    await app.goto(base + '/members/document-templates');
    await app.getByRole('button', { name: 'Vorlage hochladen' }).click();
    await app.setInputFiles('#template-file', broken);
    await app.getByRole('button', { name: 'Hochladen', exact: true }).click();
    await app.getByText('Tippfehler?').waitFor();
    await app.waitForTimeout(400);
    await shot('document-custom-fields', app.locator('.p-dialog'));

    // --- Vorlage und Ergebnis --------------------------------------------------
    const compose = async (name, content) => {
      await app.setContent(`${STYLE}<main>${content}</main>`);
      await app.waitForTimeout(300);
      await shot(name, app.locator('main'));
    };
    await app.goto('about:blank');
    await app.setViewportSize({ width: 1600, height: 900 });
    await compose('document-certificate', page('Vorlage in PowerPoint', 'slides-template-1.png', 440, 312) + ARROW +
      page('Ergebnis: Lena, mit Profilbild', 'slides-result-1.png', 440, 312) +
      page('Finn, ohne Profilbild', 'slides-result-2.png', 440, 312));
    await compose('document-letter', page('Vorlage in Word', 'letter-template-1.png', 620, 540) + ARROW +
      page('Ergebnis für Lena', 'letter-result-1.png', 620, 540));
    await compose('document-photo', step('1. Bild einfügen', crop('slides-template-1.png'), 'Irgendein Bild in der gewünschten Größe.') + ARROW +
      step('2. Alternativtext eintragen', '<div class="alt"><b>Alternativtext</b><div>{{ foto }}</div></div>', 'Rechtsklick auf das Bild, dann Alternativtext.') + ARROW +
      step('3. Fertiges Dokument', crop('slides-result-1.png'), 'Das Profilbild in gleicher Größe.'));

    const provenancePath = path.join(out, 'provenance.json');
    const provenance = JSON.parse(fs.readFileSync(provenancePath, 'utf8'));
    provenance.documents = {
      captured_on: new Date().toISOString().slice(0, 10),
      source_commit: execFileSync('git', ['rev-parse', 'HEAD'], { encoding: 'utf8' }).trim(),
      script: 'scripts/docs/capture-documents.cjs',
      accounts: ['leitung.mitte (synthetic demo account)'],
      scope: 'Certificates and form letters (#71): selection, dialogs, templates, placeholders; examples rendered with LibreOffice.',
    };
    fs.writeFileSync(provenancePath, JSON.stringify(provenance, null, 2) + '\n');
  } finally { await browser.close(); }
})().catch((error) => { console.error(error.message); process.exitCode = 1; });
