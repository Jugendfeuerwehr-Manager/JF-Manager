/*
 * Browser acceptance for certificates and form letters from Word templates (#71).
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
const shots = process.env.JF_E2E_SHOTS || path.join(process.env.TMPDIR || '/tmp', 'jf-e2e-documents');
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


/** Text of a DOCX; the backend's Python already has the library. */
function docxText(file) {
  const code = 'import sys,docx;d=docx.Document(sys.argv[1]);print(len(d.sections));print("\\n".join(p.text for p in d.paragraphs))';
  const [sections, ...lines] = execFileSync(python, ['-c', code, file], { cwd: backend, encoding: 'utf8' }).split('\n');
  return { sections: Number(sections), text: lines.join('\n') };
}

async function download(page, action, name) {
  const [file] = await Promise.all([page.waitForEvent('download', { timeout: 20000 }), action()]);
  const target = path.join(shots, name);
  await file.saveAs(target);
  return { target, name: file.suggestedFilename() };
}

async function pickTemplate(page, name) {
  await page.locator('#document-generate .p-select').click();
  await page.getByRole('option', { name }).click();
}

(async () => {
  const browser = await chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {});
  try {
    const { page } = await session(browser, 'leitung.mitte');
    const errors = [];
    page.on('pageerror', (error) => errors.push(error.message));
    let sample;

    await check('DOC-1', 'Beispielvorlage herunterladen', async () => {
      await page.goto(base + '/members/document-templates');
      sample = await download(page, () => page.getByRole('button', { name: 'Urkunde (Word)', exact: true }).click(), 'beispiel.docx');
      return sample.name;
    });

    await check('DOC-2', 'Fehlerhafte Vorlage wird mit Grund abgelehnt', async () => {
      const broken = path.join(shots, 'kaputt.docx');
      execFileSync(python, ['-c', 'import sys,docx;d=docx.Document();d.add_paragraph("{{ Vorname }}");d.save(sys.argv[1])', broken], { cwd: backend });
      await page.getByRole('button', { name: 'Vorlage hochladen' }).click();
      await page.setInputFiles('#template-file', broken);
      await page.getByRole('button', { name: 'Hochladen', exact: true }).click();
      await page.getByText('Meintest du „vorname“?').waitFor();
      await page.screenshot({ path: path.join(shots, 'document-template-error.png') });
    });

    await check('DOC-3', 'Vorlage hochladen', async () => {
      await page.setInputFiles('#template-file', sample.target);
      await page.fill('#template-name', 'Urkunde Test');
      await page.fill('#template-description', 'Querformat, mit Unterschriftenzeile');
      await page.getByRole('button', { name: 'Hochladen', exact: true }).click();
      await page.locator('.p-dialog').getByText('{{ jahr }}').waitFor();
      await page.getByRole('button', { name: 'Fertig' }).click();
      await page.locator('.templates__row', { hasText: 'Urkunde Test' }).getByText('Zum Ausfüllen: Jahr').waitFor();
      await page.waitForTimeout(400);
      await page.screenshot({ path: path.join(shots, 'document-templates.png'), fullPage: true });
    });

    await check('DOC-4', 'Auswahl bleibt beim Blättern, Kopfkästchen gilt für die Seite', async () => {
      await page.goto(base + '/members?rows=10');
      const rows = page.locator('.p-datatable-tbody > tr');
      await rows.nth(1).waitFor();
      await rows.nth(0).locator('input[type=checkbox]').check();
      await rows.nth(1).locator('input[type=checkbox]').check();
      assert(page.url().includes('/members?') || page.url().endsWith('/members'), 'Kästchen öffnet das Mitglied');
      await page.getByText('2 Mitglieder ausgewählt').waitFor();
      const next = page.locator('.p-paginator-next');
      if (await next.isEnabled()) {
        const first = await rows.nth(0).innerText();
        await next.click();
        await page.waitForFunction((text) => document.querySelector('.p-datatable-tbody > tr')?.innerText !== text, first);
        await page.locator('.p-datatable-thead input[type=checkbox]').check();
        const onPage = await rows.count();
        await page.getByText(`${2 + onPage} Mitglieder ausgewählt`).waitFor();
        await page.locator('.p-datatable-thead input[type=checkbox]').uncheck();
        await page.getByText('2 Mitglieder ausgewählt').waitFor();
        await page.locator('.p-paginator-prev').click();
        await page.waitForFunction((text) => document.querySelector('.p-datatable-tbody > tr')?.innerText === text, first);
        assert(await rows.nth(0).locator('input[type=checkbox]').isChecked(), 'Auswahl verloren');
      }
    });

    await check('DOC-5', 'Dokument für die Auswahl', async () => {
      await page.getByRole('button', { name: 'Dokument erstellen' }).click();
      await page.getByText('Ausgewählte Mitglieder (2)').waitFor();
      await pickTemplate(page, 'Urkunde Test');
      await page.waitForTimeout(400);
      await page.screenshot({ path: path.join(shots, 'document-generate.png') });
      await page.getByRole('button', { name: 'Weiter' }).click();
      await page.getByRole('button', { name: 'Je Mitglied' }).click();
      await page.context().grantPermissions(['clipboard-read', 'clipboard-write']);
      await page.evaluate(() => navigator.clipboard.writeText('2025\r\n2026\r\n'));
      await page.locator('[data-cell="0-0"]').click();
      await page.keyboard.press('ControlOrMeta+V');
      await page.getByText('2 Zeilen eingefügt.').waitFor();
      await page.screenshot({ path: path.join(shots, 'document-entries.png') });
      const file = await download(page, () => page.getByRole('button', { name: 'Word-Datei erstellen' }).click(), 'auswahl.docx');
      const { sections, text } = docxText(file.target);
      assert(sections === 2, `${sections} Abschnitte`);
      assert(!text.includes('{{'), 'Platzhalter blieb stehen');
      assert(text.indexOf('hat 2025') > 0 && text.indexOf('hat 2026') > text.indexOf('hat 2025'), 'Eigenes Feld fehlt oder steht beim falschen Mitglied');
      return file.name;
    });

    await check('DOC-6', 'Dokument für alle Treffer', async () => {
      await page.getByRole('button', { name: 'Auswahl aufheben' }).click();
      const count = Number((await page.locator('.overview-header__subtitle').innerText()).match(/\d+/)[0]);
      await page.getByRole('button', { name: 'Dokument erstellen' }).click();
      await pickTemplate(page, 'Urkunde Test');
      await page.getByRole('button', { name: 'Weiter' }).click();
      await page.fill('#custom-jahr', '2026');
      const file = await download(page, () => page.getByRole('button', { name: 'Word-Datei erstellen' }).click(), 'treffer.docx');
      assert(docxText(file.target).sections === count, `Abschnitte passen nicht zu ${count} Treffern`);
      return `${count} Mitglieder`;
    });

    await check('DOC-10', 'PowerPoint-Vorlage ergibt eine Folie je Mitglied', async () => {
      await page.goto(base + '/members/document-templates');
      const slides = await download(page, () => page.getByRole('button', { name: 'Urkunde (PowerPoint)' }).click(), 'urkunde.pptx');
      await page.getByRole('button', { name: 'Vorlage hochladen' }).click();
      await page.setInputFiles('#template-file', slides.target);
      await page.fill('#template-name', 'Urkunde als Folie');
      await page.getByRole('button', { name: 'Hochladen', exact: true }).click();
      await page.getByRole('button', { name: 'Fertig' }).click();
      await page.locator('.templates__row', { hasText: 'Urkunde als Folie' }).waitFor();
      await page.goto(base + '/members');
      const boxes = page.locator('.p-datatable-tbody input[type=checkbox]');
      await boxes.nth(0).check();
      await boxes.nth(1).check();
      await page.getByRole('button', { name: 'Dokument erstellen' }).first().click();
      await pickTemplate(page, 'Urkunde als Folie');
      await page.getByRole('button', { name: 'Weiter' }).click();
      await page.fill('#custom-jahr', '2026');
      const file = await download(page, () => page.getByRole('button', { name: 'PowerPoint-Datei erstellen' }).click(), 'folien.pptx');
      const code = 'import sys,pptx;s=pptx.Presentation(sys.argv[1]).slides;print(len(s),sum(hasattr(x,"image") for y in s for x in y.shapes),any("foto }}" in (x._element.xpath(".//p:cNvPr/@descr") or [""])[0] for y in s for x in y.shapes))';
      const count = execFileSync(python, ['-c', code, file.target], { cwd: backend, encoding: 'utf8' }).trim();
      assert(count === '2 2 False', `Folien, Bilder, offene Platzhalter: ${count}`);
      return file.name;
    });

    await check('DOC-7', 'Fehlendes Recht wird benannt', async () => {
      const letter = path.join(shots, 'material.docx');
      execFileSync(python, ['-c', 'import sys,docx;d=docx.Document();d.add_paragraph("{% for m in material %}{{ m.artikel }}{% endfor %}");d.save(sys.argv[1])', letter], { cwd: backend });
      await page.goto(base + '/members/document-templates');
      await page.getByRole('button', { name: 'Vorlage hochladen' }).click();
      await page.setInputFiles('#template-file', letter);
      await page.getByRole('button', { name: 'Hochladen', exact: true }).click();
      await page.locator('.templates__row', { hasText: 'material' }).waitFor();
      await page.goto(base + '/members');
      await page.getByRole('button', { name: 'Dokument erstellen' }).click();
      await pickTemplate(page, 'material');
      await page.getByRole('button', { name: 'Word-Datei erstellen' }).click();
      await page.getByText('nicht sehen darfst: Ausgeliehenes Material').waitFor();
    });

    await check('DOC-8', 'Ohne Exportrecht keine Schaltfläche und keine Kästchen', async () => {
      const other = await session(browser, 'betreuer.mitte');
      await other.page.goto(base + '/members');
      await other.page.locator('.p-datatable-tbody > tr').first().waitFor();
      assert(!(await other.page.getByRole('button', { name: 'Dokument erstellen' }).count()), 'Schaltfläche sichtbar');
      assert(!(await other.page.locator('.p-datatable-tbody input[type=checkbox]').count()), 'Kästchen sichtbar');
      await other.context.close();
    });

    await check('DOC-9', 'Handyansicht 390 px', async () => {
      await page.setViewportSize({ width: 390, height: 844 });
      for (const [url, name] of [['/members', 'members'], ['/members/document-templates', 'templates']]) {
        await page.goto(base + url);
        await page.waitForTimeout(1500);
        const wide = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
        await page.screenshot({ path: path.join(shots, `mobile-${name}.png`) });
        assert(wide <= 0, `${url} ist ${wide}px zu breit`);
      }
      await page.goto(base + '/members');
      await page.getByRole('button', { name: 'Dokument erstellen' }).first().click();
      await pickTemplate(page, 'Urkunde als Folie');
      await page.getByRole('button', { name: 'Weiter' }).click();
      await page.fill('#custom-jahr', '2026');
      await page.getByRole('button', { name: 'Je Mitglied' }).nth(1).click();
      await page.waitForTimeout(400);
      await page.screenshot({ path: path.join(shots, 'mobile-entries.png') });
      const cell = await page.locator('[data-cell="0-0"]').boundingBox();
      assert(cell.x >= 0 && cell.x + cell.width <= 390 && cell.height >= 44, `Eingabe passt nicht: ${JSON.stringify(cell)}`);
    });
    assert(!errors.length, errors.join('; '));
  } finally {
    await browser.close();
  }
  const failed = results.filter((result) => !result.ok);
  console.log(`${results.length - failed.length}/${results.length} bestanden, Bilder in ${shots}`);
  process.exit(failed.length ? 1 : 0);
})();
