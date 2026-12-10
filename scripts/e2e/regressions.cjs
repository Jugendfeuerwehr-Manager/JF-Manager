/* End-to-end regression checks in the browser. Run only against backend/demo.py's isolated database.
 *
 * 1. Parent account: invite, accept, delete the parent, create it again with the same e-mail
 *    address, invite and accept again, sign in. (Username and e-mail used to stay blocked.)
 * 2. Servicebook: a member who is also in the team and recorded as staff no longer keeps a
 *    past service under "Anwesenheit offen".
 *
 * Invitation mails stay in the demo's memory; the script mints the link for the open
 * invitation through manage.py shell. The invitation itself goes through the real API.
 * Usage: see scripts/e2e/README.md. Each run adds its own records; repeated runs are fine.
 */
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

const demoDir = process.env.JF_E2E_DEMO_DIR;
if (!demoDir || !path.basename(demoDir).startsWith('jf-manager-demo-')) {
  throw new Error('JF_E2E_DEMO_DIR must be the temporary directory created by demo.py.');
}
const env = Object.fromEntries(fs.readFileSync(path.join(demoDir, 'demo.env'), 'utf8')
  .trim().split('\n').map(line => [line.slice(0, line.indexOf('=')), line.slice(line.indexOf('=') + 1)]));
if (env.DJANGO_SETTINGS_MODULE !== 'jf_manager_backend.demo_settings' ||
    path.resolve(env.JF_DEMO_DATABASE) !== path.join(path.resolve(demoDir), 'demo.sqlite3')) {
  throw new Error('Refusing non-isolated database.');
}
const base = process.env.JF_E2E_URL || 'http://127.0.0.1:5174';
if (!['localhost', '127.0.0.1'].includes(new URL(base).hostname)) throw new Error('Local demo only.');
const login = JSON.parse(fs.readFileSync(path.join(demoDir, 'login.json'), 'utf8'));
const run = Date.now().toString(36);
const PASSWORD = 'Feuerwehr-Zugang-2026!';
const scenarios = (process.env.JF_E2E_SCENARIOS || 'parent,servicebook').split(',');

/** Runs Python in the demo backend; the last output line is parsed as JSON. */
function django(code) {
  const lines = code.split('\n').filter(line => line.trim());
  const indent = Math.min(...lines.map(line => line.match(/^ */)[0].length));
  code = lines.map(line => line.slice(indent)).join('\n');
  const out = execFileSync(process.env.JF_DEMO_PYTHON || 'python', ['manage.py', 'shell', '-c', code], {
    cwd: path.resolve('backend'), env: {...process.env, ...env, PIPENV_DONT_LOAD_ENV: '1'}, encoding: 'utf8',
  }).trim().split('\n');
  return JSON.parse(out[out.length - 1]);
}

function invitationLink(parentId) {
  // Same token handling as resend(): only the hash is stored.
  return django(`
import json
from portal.invitations import _new_token
from portal.models import Invitation
inv = Invitation.objects.get(parent_id=${parentId}, accepted_at__isnull=True, revoked_at__isnull=True)
raw = _new_token(inv); inv.save(update_fields=["token_hash", "expires_at"])
print(json.dumps(raw))`);
}

async function main() {
  const browser = await chromium.launch({headless: true,
    ...(process.env.CHROME_PATH ? {executablePath: process.env.CHROME_PATH} : {})});
  const step = name => console.log('✓ ' + name);
  try {
    const context = await browser.newContext({viewport: {width: 1280, height: 900}});
    const page = await context.newPage();
    const csrf = async () => (await context.cookies()).find(c => c.name === 'csrftoken')?.value;
    const api = async (method, route, data, expected) => {
      const response = await page.request.fetch(base + '/api/v1' + route, {
        method, data, headers: {'X-CSRFToken': await csrf(), Referer: base + '/'},
      });
      const body = await response.text();
      if (expected ? response.status() !== expected : !response.ok()) {
        throw new Error(`${method} ${route}: ${response.status()} ${body}`);
      }
      return body ? JSON.parse(body) : null;
    };

    // --- staff login ------------------------------------------------------
    await page.goto(base + '/login');
    await page.fill('#username', login.username);
    await page.fill('#password', login.password);
    await page.getByRole('button', {name: 'Anmelden', exact: true}).click();
    await page.locator('#mfa-code').waitFor();
    // A TOTP code is accepted once: after a rejected code wait for the next 30 s window.
    for (let attempt = 1; ; attempt++) {
      const code = execFileSync(process.env.JF_DEMO_PYTHON || 'python', ['manage.py', 'demo_totp', 'admin'], {
        cwd: path.resolve('backend'), env: {...process.env, ...env, PIPENV_DONT_LOAD_ENV: '1'}, encoding: 'utf8',
      }).trim().split(/\s+/).pop();
      await page.fill('#mfa-code', code);
      await page.getByRole('button', {name: 'Bestätigen', exact: true}).click();
      try {
        await page.waitForURL(base + '/', {timeout: 5000});
        break;
      } catch (error) {
        if (attempt >= 3) throw error;
        await page.waitForTimeout((30 - (Date.now() / 1000) % 30) * 1000 + 1000);
      }
    }
    step('Anmeldung als Verwaltung');

    // --- 1. parent account: delete and register again ---------------------
    if (scenarios.includes('parent')) {
      const email = `e2e.eltern.${run}@example.invalid`;
      const setup = django(`
  import json
  from departments.models import Department
  from members.models import Member
  child = Member.objects.filter(departments__isnull=False, anonymized_at__isnull=True).order_by("pk").first()
  print(json.dumps({"child": child.pk}))`);
      const createParent = () => api('POST', '/parents/', {
        name: 'Erika', lastname: `E2E-${run}`, email, children: [setup.child],
      }, 201);
      const acceptInBrowser = async parentId => {
        const raw = invitationLink(parentId);
        const visitor = await browser.newContext({viewport: {width: 390, height: 844}});
        const tab = await visitor.newPage();
        await tab.goto(`${base}/passwort-festlegen#token=${raw}`);
        await tab.locator('#accept-password input, input#accept-password').first().fill(PASSWORD);
        await tab.locator('#accept-password-confirm input, input#accept-password-confirm').first().fill(PASSWORD);
        await tab.locator('label[for="accept-privacy"]').click();
        await tab.getByRole('button', {name: 'Zugang einrichten'}).click();
        await tab.getByText('Dein Zugang ist eingerichtet.').waitFor();
        await visitor.close();
      };

      const parent = await createParent();
      await api('POST', '/portal/invitations/', {parent: parent.id}, 201);
      await acceptInBrowser(parent.id);
      step('Elternteil eingeladen, Zugang im Browser eingerichtet');

      await api('DELETE', `/parents/${parent.id}/`, undefined, 204);
      step('Elternteil gelöscht');

      const again = await createParent();
      await api('POST', '/portal/invitations/', {parent: again.id}, 201); // was 409 account_exists
      await acceptInBrowser(again.id);
      step('Gleiche E-Mail-Adresse erneut eingeladen und registriert');

      const portal = await browser.newContext({viewport: {width: 390, height: 844}});
      const portalPage = await portal.newPage();
      await portalPage.goto(base + '/login');
      await portalPage.fill('#username', email);
      await portalPage.fill('#password', PASSWORD);
      await portalPage.getByRole('button', {name: 'Anmelden', exact: true}).click();
      await portalPage.waitForURL(url => url.pathname.startsWith('/portal'));
      await portal.close();
      step('Neues Elternkonto meldet sich im Portal an');
    }

    // --- 2. servicebook: member recorded in the team ----------------------
    if (scenarios.includes('servicebook')) {
      const topic = `E2E Team-Erfassung ${run}`;
      const service = django(`
  import json
  from datetime import timedelta
  from django.utils import timezone
  from departments.models import Department, UserDepartmentRole
  from members.models import Group, Member
  from participation.models import SessionParticipation
  from portal.models import AccountLink
  from servicebook.models import Attendance, Service
  from training.models import TrainingSession
  from users.models import CustomUser
  department = Department.objects.order_by("pk").first()
  group = Group.objects.create(name="E2E ${run}")
  members = []
  for name in ("Ida", "Ben", "Tom"):
      member = Member.objects.create(name=name, lastname="E2E-${run}", group=group)
      member.departments.add(department)
      members.append(member)
  trainer = CustomUser.objects.create_user("e2e.team.${run}", first_name="Tom", last_name="Team-${run}")
  UserDepartmentRole.objects.create(user=trainer, department=department)
  AccountLink.objects.create(user=trainer, member=members[2], status="confirmed")
  day = timezone.localdate() - timedelta(days=2)
  session = TrainingSession.objects.create(title="${topic}", date=day, start_time="18:00", end_time="20:00",
      department=department, status="published")
  session.groups.set([group])
  SessionParticipation.objects.update_or_create(session=session, defaults={"mode": "opt_out"})
  start = timezone.now() - timedelta(days=2)
  service = Service.objects.create(start=start, end=start + timedelta(hours=2), department=department,
      training_session=session, topic="${topic}")
  for member in members[:2]:
      Attendance.objects.create(service=service, person=member, state="A")
  print(json.dumps({"id": service.pk, "department": department.pk, "trainer": trainer.get_full_name()}))`);

      const overviewOpen = async () => (await api('GET', `/servicebook/services/overview/?department=${service.department}`))
        .open.map(card => card.id);
      assert.ok((await overviewOpen()).includes(service.id), 'Dienst steht vor der Team-Erfassung unter „offen“');

      await page.setViewportSize({width: 390, height: 844});
      await page.goto(base + '/servicebook');
      const openSection = page.locator('section[aria-labelledby="ml-open"]');
      await openSection.getByText(topic).waitFor();
      step('Dienst erscheint in der Übersicht unter „Anwesenheit offen“');

      await page.goto(`${base}/servicebook/${service.id}/attendance`);
      await page.getByRole('tab', {name: 'Betreuende'}).click();
      await page.getByRole('group', {name: `Anwesenheit von ${service.trainer}`})
        .getByRole('button', {name: 'Anwesend'}).click();
      await page.getByText('Gespeichert').first().waitFor().catch(() => page.waitForTimeout(1500));
      step('Mitglied im Team als anwesend erfasst');

      await page.getByRole('tab', {name: 'Anwesenheit'}).click();
      const panel = page.getByRole('tabpanel');
      await panel.getByRole('button', {name: /^Alle/}).click();
      await panel.getByLabel('Person suchen').fill(`Tom E2E-${run}`);
      const row = panel.locator('li.person', {hasText: `Tom E2E-${run}`});
      await row.getByText('Als Betreuer/in erfasst – zählt hier nicht').waitFor();
      assert.ok(await row.getByRole('button', {name: 'Anwesend'}).isDisabled(), 'Teilnehmerzeile ist gesperrt');
      await panel.getByRole('button', {name: /^Offen/}).click();
      await panel.getByText('Keine passenden Personen.').waitFor();
      step('Teilnehmendenliste: Team-Erfassung zählt nicht als offen');

      assert.ok(!(await overviewOpen()).includes(service.id), 'Dienst ist nach der Team-Erfassung abgeschlossen');
      await page.goto(base + '/servicebook');
      await page.waitForTimeout(1500);
      assert.equal(await openSection.getByText(topic).count(), 0, 'Dienst hängt nicht mehr unter „offen“');
      step('Dienst verschwindet aus „Anwesenheit offen“');
    }
  } finally {
    await browser.close();
  }
}

main().then(() => console.log('Alle E2E-Prüfungen bestanden.'), error => {
  console.error(error);
  process.exitCode = 1;
});
