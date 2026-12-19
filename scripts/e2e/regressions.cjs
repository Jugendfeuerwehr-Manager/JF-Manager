/* End-to-end regression checks in the browser. Run only against backend/demo.py's isolated database.
 *
 * 1. Parent account: invite, accept, delete the parent, create it again with the same e-mail
 *    address, invite and accept again, sign in. (Username and e-mail used to stay blocked.)
 * 2. Servicebook: a member who is also in the team and recorded as staff no longer keeps a
 *    past service under "Anwesenheit offen".
 * 3. Application forms (#44), on a phone: a department role sees an organisation form read-only
 *    instead of losing its edits, removes a section through the app's own dialog, deletes an
 *    unused form, and cannot delete a form with applications.
 * 4. Committee meetings (#52): a department youth director edits a meeting (sealed fields locked
 *    once it has decisions), deletes a meeting after the impact warning, which lifts its decisions
 *    and reopens the applications, and cannot delete a meeting whose application was taken over.
 * 5. Deleting applications and text blocks: a department youth director deletes a decided and a
 *    taken-over application after the warning (the member stays), manages text blocks and
 *    deletes one a form draft uses (the draft keeps its text); central blocks stay read-only.
 * 6. Feedback for parents (#58), on a phone: a department youth director writes feedback at the
 *    attendance of a service; the parent is told by mail and inbox without the text and reads it
 *    in the portal; the director reveals the encrypted text in the child's profile after a
 *    step-up (logged), edits it without a new message and deletes it, and the portal is empty.
 * 7. Exercise attachments (#75): Betreuer (plus "Übungsanhänge lesen", as reported), Jugendleiter
 *    and Abteilungsjugendwart each open the handout of a released exercise, see the PDF drawn in
 *    the app's viewer, download it byte for byte within a time budget, and fetch every file
 *    address the API hands out. The links alone grant nothing: anonymous visitors, a role
 *    without training rights and the same roles for another department's exercise get no file.
 *
 * Invitation mails stay in the demo's memory; the script mints the link for the open
 * invitation through manage.py shell. The invitation itself goes through the real API.
 * Usage: see scripts/e2e/README.md. Each run adds its own records; repeated runs are fine.
 */
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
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
const scenarios = (process.env.JF_E2E_SCENARIOS || 'parent,servicebook,forms,meetings,removal,feedback,attachments').split(',');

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

/** Publishes every legal text once, so demo forms can be published. */
const PUBLISH_LEGAL_TEXTS = `
from privacy.models import LegalPage
from privacy.services import legal
for kind in LegalPage.Kind.values:
    if legal.published(kind) is None:
        page = legal.get_page(kind)
        legal.save_draft(page, title=kind, body="<p>Demo</p>", user=None)
        legal.publish(page, user=None)`;

/** Account with exactly the standard "Abteilungsjugendwart" template in the first department, with MFA. */
function youthDirector(tag) {
  return django(`
  import json
  from django.contrib.auth.models import Group, Permission
  from django.utils import timezone
  from departments.models import Department, UserDepartmentRole
  from departments.role_catalog import ROLE_SPECS
  from users.mfa import generate_secret
  from users.models import CustomUser, MFADevice
  department = Department.objects.order_by("pk").first()
  spec = next(spec for spec in ROLE_SPECS if spec.key == "department_youth_director")
  group = Group.objects.create(name="E2E Abteilungsjugendwart ${tag} ${run}")
  group.permissions.set([Permission.objects.get(content_type__app_label=name.split(".")[0], codename=name.split(".")[1])
      for name in spec.permissions])
  user = CustomUser.objects.create_user("e2e.${tag}.${run}", password="${PASSWORD}", first_name="Jana", last_name="Jugendwart")
  UserDepartmentRole.objects.create(user=user, department=department).groups.add(group)
  # The role needs MFA; give the account an authenticator like seed_demo does.
  MFADevice.objects.create(user=user, secret=generate_secret(), confirmed_at=timezone.now())
  print(json.dumps(user.username))`);
}

/** Account with a standard role template (plus single rights) in the first department, with MFA. */
function roleAccount(tag, specKey, extra = []) {
  return django(`
  import json
  from django.contrib.auth.models import Group, Permission
  from django.utils import timezone
  from departments.models import Department, UserDepartmentRole
  from departments.role_catalog import ROLE_SPECS
  from users.mfa import generate_secret
  from users.models import CustomUser, MFADevice
  department = Department.objects.order_by("pk").first()
  spec = next((spec for spec in ROLE_SPECS if spec.key == "${specKey}"), None)
  names = [*(spec.permissions if spec else ()), *${JSON.stringify(extra)}]
  group = Group.objects.create(name="E2E ${tag} ${run}")
  group.permissions.set([Permission.objects.get(content_type__app_label=name.split(".")[0], codename=name.split(".")[1])
      for name in names])
  user = CustomUser.objects.create_user("e2e.${tag}.${run}", password="${PASSWORD}", first_name="E2E", last_name="${tag}")
  UserDepartmentRole.objects.create(user=user, department=department).groups.add(group)
  MFADevice.objects.create(user=user, secret=generate_secret(), confirmed_at=timezone.now())
  print(json.dumps(user.username))`);
}

/** A valid one-page PDF showing `label`, padded with an unreferenced binary stream to about `size` bytes. */
function samplePdf(label, size) {
  const parts = [];
  const offsets = [];
  let length = 0;
  const push = chunk => {
    const buffer = Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk, 'latin1');
    parts.push(buffer);
    length += buffer.length;
  };
  const object = (body, stream) => {
    offsets.push(length);
    push(`${offsets.length} 0 obj\n${body}\n`);
    if (stream) {
      push('stream\n');
      push(stream);
      push('\nendstream\n');
    }
    push('endobj\n');
  };
  const text = Buffer.from(`BT /F1 28 Tf 72 720 Td (${label}) Tj ET`, 'latin1');
  const filler = crypto.randomBytes(Math.max(0, size - 1024));
  push('%PDF-1.4\n%\xe2\xe3\xcf\xd3\n');
  object('<< /Type /Catalog /Pages 2 0 R >>');
  object('<< /Type /Pages /Kids [3 0 R] /Count 1 >>');
  object('<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>');
  object(`<< /Length ${text.length} >>`, text);
  object('<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>');
  object(`<< /Length ${filler.length} >>`, filler);
  const xref = length;
  push(`xref\n0 ${offsets.length + 1}\n0000000000 65535 f \n`);
  for (const offset of offsets) push(`${String(offset).padStart(10, '0')} 00000 n \n`);
  push(`trailer\n<< /Size ${offsets.length + 1} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`);
  return Buffer.concat(parts);
}

const sha256 = bytes => crypto.createHash('sha256').update(bytes).digest('hex');

/** Signs in with password and the account's current authenticator code. */
async function signInWithMfa(tab, username) {
  await tab.goto(base + '/login');
  await tab.fill('#username', username);
  await tab.fill('#password', PASSWORD);
  await tab.getByRole('button', {name: 'Anmelden', exact: true}).click();
  await tab.locator('#mfa-code').waitFor();
  await tab.fill('#mfa-code', django(`
  import json
  from users.mfa import current_step, totp_at
  from users.models import MFADevice
  print(json.dumps(totp_at(MFADevice.objects.get(user__username="${username}").secret, current_step())))`));
  await tab.getByRole('button', {name: 'Bestätigen', exact: true}).click();
  await tab.waitForURL(url => !url.pathname.startsWith('/login'));
}

/** A code the account has not used yet (sign-in already spent the current one). */
function freshCode(username) {
  return django(`
  import json
  from users.mfa import current_step, totp_at
  from users.models import MFADevice
  device = MFADevice.objects.get(user__username="${username}")
  print(json.dumps(totp_at(device.secret, max(current_step(), device.last_used_step + 1))))`);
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
    /** Accepts the parent's open invitation in a fresh phone browser. */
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

    // --- 3. application forms: read-only organisation form, delete ---------
    if (scenarios.includes('forms')) {
      const setup = django(`
  import json
  from django.contrib.auth.models import Group, Permission
  from django.utils import timezone
  from admissions.models import Application
  from admissions.services import forms
  from departments.models import Department, UserDepartmentRole
  from privacy.models import LegalPage
  from privacy.services import legal
  for kind in LegalPage.Kind.values:
      if legal.published(kind) is None:
          page = legal.get_page(kind)
          legal.save_draft(page, title=kind, body="<p>Demo</p>", user=None)
          legal.publish(page, user=None)
  department = Department.objects.order_by("pk").first()
  own = forms.create_form(department=department, title="E2E Abteilung ${run}")
  central = forms.create_form(department=None, title="E2E Organisation ${run}")
  used = forms.create_form(department=department, title="E2E Mit Antrag ${run}")
  Application.objects.create(form_version=forms.publish(used), department=department, answers={},
      applicant_name="Mia E2E", submitted_at=timezone.now())
  group = Group.objects.create(name="E2E Formulare ${run}")
  # Exactly the standard "admission_editor" block of the department youth director.
  from departments.role_catalog import PERMISSION_BLOCKS
  names = [name.split(".") for name in PERMISSION_BLOCKS["admission_editor"]]
  group.permissions.set([Permission.objects.get(content_type__app_label=app, codename=code) for app, code in names])
  from users.models import CustomUser
  user = CustomUser.objects.create_user("e2e.forms.${run}", password="${PASSWORD}", first_name="Fiona", last_name="Form")
  UserDepartmentRole.objects.create(user=user, department=department).groups.add(group)
  print(json.dumps({"own": own.pk, "central": central.pk, "used": used.pk, "username": user.username,
      "sections": len(own.draft_schema["pages"][0]["sections"])}))`);

      const phone = await browser.newContext({viewport: {width: 390, height: 844}, hasTouch: true, isMobile: true});
      const mobile = await phone.newPage();
      // Native confirm() must not be needed: refuse it like an in-app browser would.
      mobile.on('dialog', dialog => dialog.dismiss());
      await mobile.goto(base + '/login');
      await mobile.fill('#username', setup.username);
      await mobile.fill('#password', PASSWORD);
      await mobile.getByRole('button', {name: 'Anmelden', exact: true}).click();
      await mobile.waitForURL(url => !url.pathname.startsWith('/login'));
      step('Anmeldung mit Abteilungsrolle am Handy');

      await mobile.goto(`${base}/aufnahme/formulare/${setup.central}`);
      await mobile.getByText('Dieses Formular gilt für die ganze Organisation').waitFor();
      assert.equal(await mobile.getByRole('button', {name: 'Löschen', exact: true}).count(), 0, 'kein Löschen am Organisationsformular');
      step('Organisationsformular ist für die Abteilungsrolle nur lesbar');

      await mobile.goto(base + '/aufnahme/formulare');
      await mobile.locator('li', {hasText: `E2E Organisation ${run}`}).getByText('Nur lesbar').waitFor();
      await mobile.getByText('Abteilungs-Switcher').waitFor();
      step('Liste: „Nur lesbar“ und Hinweis auf den Abteilungs-Switcher');

      await mobile.goto(`${base}/aufnahme/formulare/${setup.own}`);
      await mobile.getByRole('button', {name: /^Abschnitt .* entfernen$/}).first().tap();
      const confirmDialog = mobile.getByRole('dialog');
      await confirmDialog.getByRole('heading', {name: 'Abschnitt entfernen?'}).waitFor();
      const autosave = mobile.waitForResponse(response =>
        response.url().includes(`/admissions/forms/${setup.own}/`) && response.request().method() === 'PATCH');
      await confirmDialog.getByRole('button', {name: 'Löschen'}).tap();
      assert.equal((await autosave).status(), 200, 'Autosave nach dem Entfernen');
      const saved = await mobile.evaluate(async id => (await fetch(`/api/v1/admissions/forms/${id}/`)).json(), setup.own);
      assert.equal(saved.draft_schema.pages[0].sections.length, setup.sections - 1, 'Abschnitt ist gespeichert entfernt');
      step('Abschnitt per eigenem Dialog entfernt und gespeichert');

      await mobile.getByRole('button', {name: 'Löschen', exact: true}).tap();
      await confirmDialog.getByRole('heading', {name: 'Formular löschen?'}).waitFor();
      await confirmDialog.getByRole('button', {name: 'Löschen'}).tap();
      await mobile.waitForURL(base + '/aufnahme/formulare');
      const gone = await mobile.evaluate(async id => (await fetch(`/api/v1/admissions/forms/${id}/`)).status, setup.own);
      assert.equal(gone, 404, 'Formular ist gelöscht');
      step('Unbenutztes Formular am Handy gelöscht');

      await mobile.goto(`${base}/aufnahme/formulare/${setup.used}`);
      await mobile.getByRole('button', {name: /Zugang & Einstellungen/}).tap();
      await mobile.getByText('lässt es sich nicht löschen').waitFor();
      assert.equal(await mobile.getByRole('button', {name: /löschen/i}).count(), 0, 'kein Löschen bei Anträgen');
      step('Formular mit Antrag lässt sich nicht löschen, Hinweis auf „Aktiv“');
      await phone.close();
    }

    // --- 4. committee meetings: edit, delete with impact warning (#52) ----
    if (scenarios.includes('meetings')) {
      const setup = django(`
  import json
  from django.utils import timezone
  from admissions.models import Application, CommitteeMeeting
  from admissions.services import decisions, forms
  from departments.models import Department
  ${PUBLISH_LEGAL_TEXTS.trim().split('\n').join('\n  ')}
  department = Department.objects.order_by("pk").first()
  version = forms.publish(forms.create_form(department=department, title="E2E Sitzungen ${run}"))
  today = timezone.localdate()
  def application(name):
      return Application.objects.create(form_version=version, department=department, answers={},
          applicant_name=f"{name} E2E-${run}", submitted_at=timezone.now())
  def meeting(body):
      return CommitteeMeeting.objects.create(department=department, body=f"{body} ${run}", date=today, protocol_ref="P-1")
  decided, empty, blocked = meeting("E2E Beschlossen"), meeting("E2E Leer"), meeting("E2E Übernommen")
  apps = [application("Mia"), application("Ben"), application("Lea")]
  decisions.record_decision(apps[0], outcome="approved", decided_on=today, meeting=decided)
  decisions.record_decision(apps[1], outcome="rejected", decided_on=today, meeting=decided)
  decisions.record_decision(apps[2], outcome="approved", decided_on=today, meeting=blocked)
  Application.objects.filter(pk=apps[2].pk).update(status="taken_over")
  print(json.dumps({"decided": decided.pk, "empty": empty.pk, "blocked": blocked.pk,
      "applications": [item.pk for item in apps], "department": department.pk}))`);

      const warden = await browser.newContext({viewport: {width: 1280, height: 900}});
      const tab = await warden.newPage();
      await signInWithMfa(tab, youthDirector('meetings'));
      const get = route => tab.evaluate(async url => (await fetch(url)).json(), '/api/v1' + route);
      step('Anmeldung als Abteilungsjugendwart');

      await tab.goto(base + '/aufnahme/sitzungen');
      const row = body => tab.locator('tbody tr', {hasText: `${body} ${run}`});
      const dialog = tab.getByRole('dialog');

      // Empty meeting: everything can change.
      await row('E2E Leer').getByRole('button', {name: /bearbeiten$/}).click();
      await dialog.getByRole('heading', {name: 'Sitzung bearbeiten'}).waitFor();
      assert.ok(await dialog.locator('#m-date').isEnabled(), 'Datum ohne Beschlüsse änderbar');
      await dialog.locator('#m-protocol').fill(`P-E2E-${run}`);
      await dialog.locator('#m-body').fill(`E2E Leer geändert ${run}`);
      await dialog.getByRole('button', {name: 'Speichern'}).click();
      await row('E2E Leer geändert').getByText(`P-E2E-${run}`).waitFor();
      assert.equal((await get(`/admissions/meetings/${setup.empty}/`)).protocol_ref, `P-E2E-${run}`);
      step('Sitzung ohne Beschlüsse bearbeitet');

      // Meeting with decisions: sealed fields locked, note still editable.
      await row('E2E Beschlossen').getByRole('button', {name: /bearbeiten$/}).click();
      await dialog.getByText('Beschlüsse versiegelt').waitFor();
      for (const field of ['#m-department', '#m-date', '#m-protocol']) {
        assert.ok(await dialog.locator(field).isDisabled(), `${field} ist gesperrt`);
      }
      await dialog.locator('#m-note').fill('Ort: Gerätehaus');
      await dialog.getByRole('button', {name: 'Speichern'}).click();
      await dialog.waitFor({state: 'hidden'});
      assert.equal((await get(`/admissions/meetings/${setup.decided}/`)).note, 'Ort: Gerätehaus');
      step('Sitzung mit Beschlüssen: Abteilung, Datum, Protokoll gesperrt, Notiz gespeichert');

      // Taken-over application blocks the deletion.
      await row('E2E Übernommen').getByRole('button', {name: /löschen$/}).click();
      await dialog.getByRole('heading', {name: 'Sitzung löschen?'}).waitFor();
      await dialog.getByText('Der Antrag ist bereits als Mitglied übernommen.').waitFor();
      assert.ok(await dialog.getByRole('button', {name: 'Löschen und Beschlüsse aufheben'}).isDisabled(), 'Löschen gesperrt');
      await dialog.getByRole('button', {name: 'Abbrechen'}).click();
      await dialog.waitFor({state: 'hidden'});
      step('Sitzung mit übernommenem Antrag lässt sich nicht löschen');

      // Delete with warning: decisions are lifted, applications open again, seals still valid.
      await row('E2E Beschlossen').getByRole('button', {name: /löschen$/}).click();
      await dialog.getByText('2 Beschlüsse dieser Sitzung werden').waitFor();
      await dialog.getByText(`Mia E2E-${run}`).waitFor();
      await dialog.getByText('Angenommen → Eingegangen').waitFor();
      await dialog.getByText('Abgelehnt → Eingegangen').waitFor();
      await dialog.getByRole('button', {name: 'Löschen und Beschlüsse aufheben'}).click();
      await row('E2E Beschlossen').waitFor({state: 'detached'});
      for (const id of setup.applications.slice(0, 2)) {
        assert.equal((await get(`/admissions/applications/${id}/`)).status, 'submitted', `Antrag ${id} wieder offen`);
        const check = await get(`/admissions/applications/${id}/verify/`);
        assert.ok(check.valid, `Siegelkette von Antrag ${id} gültig`);
        // Created directly in the demo, so the chain starts with the decision (no submission seal).
        assert.deepEqual(check.seals.map(seal => [seal.kind, seal.revoked]), [['decision', true], ['decision_revoked', false]]);
      }
      step('Sitzung nach Hinweis gelöscht, Beschlüsse aufgehoben, Anträge wieder offen');

      await tab.goto(`${base}/aufnahme/antraege/${setup.applications[0]}`);
      await tab.getByText('Beschluss aufgehoben').waitFor();
      await tab.getByText('aufgehoben', {exact: true}).waitFor();
      step('Antragsdetail zeigt die Aufhebung in den Siegeln');

      await tab.goto(base + '/aufnahme/sitzungen');
      await row('E2E Leer geändert').getByRole('button', {name: /löschen$/}).click();
      await dialog.getByRole('button', {name: 'Löschen', exact: true}).click();
      await row('E2E Leer geändert').waitFor({state: 'detached'});
      const gone = await tab.evaluate(async id => (await fetch(`/api/v1/admissions/meetings/${id}/`)).status, setup.empty);
      assert.equal(gone, 404, 'leere Sitzung gelöscht');
      step('Leere Sitzung gelöscht');
      await warden.close();
    }

    // --- 5. deleting applications and text blocks -------------------------
    if (scenarios.includes('removal')) {
      const setup = django(`
  import json
  from django.utils import timezone
  from admissions.models import AdmissionTextBlock, Application, CommitteeMeeting
  from admissions.services import decisions, forms
  from departments.models import Department
  from members.models import Member
  ${PUBLISH_LEGAL_TEXTS.trim().split('\n').join('\n  ')}
  department = Department.objects.order_by("pk").first()
  form = forms.create_form(department=department, title="E2E Löschen ${run}")
  version = forms.publish(form)
  today = timezone.localdate()
  def application(name):
      return Application.objects.create(form_version=version, department=department, answers={},
          applicant_name=f"{name} E2E-${run}", submitted_at=timezone.now())
  decided, taken = application("Ole"), application("Tim")
  meeting = CommitteeMeeting.objects.create(department=department, body="E2E Ausschuss ${run}", date=today)
  decisions.record_decision(decided, outcome="approved", decided_on=today, meeting=meeting)
  member = Member.objects.create(name="Tim", lastname="E2E-${run}")
  member.departments.add(department)
  Application.objects.filter(pk=taken.pk).update(status="taken_over", member=member)
  used = AdmissionTextBlock.objects.create(department=department, title="E2E Hinweis ${run}", body="<p>Bitte Passbild ${run}</p>")
  central = AdmissionTextBlock.objects.create(department=None, title="E2E Zentral ${run}", body="<p>Für alle</p>")
  schema = form.draft_schema
  hint = next(el for page in schema["pages"] for section in page["sections"] for el in section["elements"] if el["type"] == "richtext")
  hint.update({"text_block": used.pk, "html": ""})
  forms.save_draft(form, schema)
  print(json.dumps({"decided": decided.pk, "taken": taken.pk, "member": member.pk, "meeting": meeting.pk,
      "form": form.pk, "element": hint["id"], "used": used.pk, "central": central.pk}))`);

      const warden = await browser.newContext({viewport: {width: 1280, height: 900}});
      const tab = await warden.newPage();
      await signInWithMfa(tab, youthDirector('removal'));
      const status = route => tab.evaluate(async url => (await fetch(url)).status, '/api/v1' + route);
      const dialog = tab.getByRole('dialog');
      step('Anmeldung als Abteilungsjugendwart');

      await tab.goto(`${base}/aufnahme/antraege/${setup.decided}`);
      await tab.getByRole('button', {name: 'Antrag löschen'}).click();
      await dialog.getByRole('heading', {name: 'Antrag löschen?'}).waitFor();
      await dialog.getByText(`Sitzung E2E Ausschuss ${run}`).waitFor();
      await dialog.getByRole('button', {name: 'Endgültig löschen'}).click();
      await tab.waitForURL(base + '/aufnahme/antraege');
      assert.equal(await status(`/admissions/applications/${setup.decided}/`), 404, 'Antrag gelöscht');
      const meeting = await tab.evaluate(async id => (await fetch(`/api/v1/admissions/meetings/${id}/`)).json(), setup.meeting);
      assert.equal(meeting.decision_count, 0, 'Beschluss mitgelöscht, Sitzung bleibt');
      step('Beschlossenen Antrag nach Hinweis gelöscht, Sitzung bleibt ohne Beschluss');

      await tab.goto(`${base}/aufnahme/antraege/${setup.taken}`);
      await tab.getByRole('button', {name: 'Antrag löschen'}).click();
      await dialog.getByText(`schon als Mitglied Tim E2E-${run} übernommen`).waitFor();
      await dialog.getByRole('button', {name: 'Endgültig löschen'}).click();
      await tab.waitForURL(base + '/aufnahme/antraege');
      assert.equal(await status(`/admissions/applications/${setup.taken}/`), 404, 'übernommener Antrag gelöscht');
      assert.equal(await status(`/members/${setup.member}/`), 200, 'Mitglied bleibt');
      step('Übernommenen Antrag mit Warnung gelöscht, Mitglied bleibt');

      await tab.goto(base + '/aufnahme/textbausteine');
      const row = title => tab.locator('tbody tr', {hasText: title});
      await row(`E2E Zentral ${run}`).getByText('Nur lesbar').waitFor();
      step('Zentraler Textbaustein ist für die Abteilung nur lesbar');

      await tab.getByRole('button', {name: 'Textbaustein anlegen'}).click();
      await dialog.locator('#tb-title').fill(`E2E Neu ${run}`);
      await dialog.locator('#tb-body').fill('<p>Neu</p>');
      await dialog.getByRole('button', {name: 'Anlegen'}).click();
      await row(`E2E Neu ${run}`).getByRole('button', {name: /bearbeiten$/}).click();
      await dialog.locator('#tb-title').fill(`E2E Neu geändert ${run}`);
      await dialog.getByRole('button', {name: 'Speichern'}).click();
      await row(`E2E Neu geändert ${run}`).waitFor();
      await row(`E2E Neu geändert ${run}`).getByRole('button', {name: /löschen$/}).click();
      await dialog.getByText('Bereits veröffentlichte Formularversionen').waitFor();
      await dialog.getByRole('button', {name: 'Löschen', exact: true}).click();
      await row(`E2E Neu geändert ${run}`).waitFor({state: 'detached'});
      step('Textbaustein angelegt, bearbeitet und gelöscht');

      await row(`E2E Hinweis ${run}`).getByRole('button', {name: /löschen$/}).click();
      await dialog.getByText('Ein Formularentwurf verwendet').waitFor();
      await dialog.getByText(`E2E Löschen ${run}`).waitFor();
      await dialog.getByRole('button', {name: 'Löschen', exact: true}).click();
      await row(`E2E Hinweis ${run}`).waitFor({state: 'detached'});
      const draft = django(`
  import json
  from admissions.models import AdmissionForm
  form = AdmissionForm.objects.get(pk=${setup.form})
  print(json.dumps(next(el for page in form.draft_schema["pages"] for section in page["sections"]
      for el in section["elements"] if el["id"] == "${setup.element}")))`);
      assert.equal(draft.text_block, undefined, 'Entwurf verweist nicht mehr auf den Baustein');
      assert.equal(draft.html, `<p>Bitte Passbild ${run}</p>`, 'Entwurf behält den Text');
      step('Verwendeten Textbaustein nach Hinweis gelöscht, Entwurf behält den Text');
      await warden.close();
    }

    // --- 6. feedback for parents: write at the service, read in the portal --
    if (scenarios.includes('feedback')) {
      const director = youthDirector('feedback');
      // Deleting entries is not part of any standard role; administrators grant it explicitly.
      django(`
  import json
  from django.contrib.auth.models import Group, Permission
  Group.objects.get(name="E2E Abteilungsjugendwart feedback ${run}").permissions.add(
      Permission.objects.get(content_type__app_label="members", codename="delete_event"))
  print(json.dumps(True))`);
      const marker = `Lea hat heute beim Knotenkunde-Dienst toll geholfen ${run}`;
      const edited = `Lea hat heute beim Knotenkunde-Dienst sehr toll geholfen ${run}`;
      const setup = django(`
  import json
  from datetime import timedelta
  from django.utils import timezone
  from departments.models import Department
  from members.models import Member
  from servicebook.models import Attendance, Service
  department = Department.objects.order_by("pk").first()
  child = Member.objects.create(name="Lea", lastname="E2E-${run}")
  child.departments.add(department)
  start = timezone.now() - timedelta(hours=3)
  service = Service.objects.create(start=start, end=start + timedelta(hours=2), department=department,
      topic="E2E Knotenkunde ${run}")
  Attendance.objects.create(service=service, person=child, state="A")
  print(json.dumps({"child": child.pk, "service": service.pk, "name": child.get_full_name() if hasattr(child, "get_full_name") else f"{child.name} {child.lastname}"}))`);
      const email = `e2e.rueckmeldung.${run}@example.invalid`;
      const parent = await api('POST', '/parents/', {name: 'Erik', lastname: `E2E-${run}`, email, children: [setup.child]}, 201);
      await api('POST', '/portal/invitations/', {parent: parent.id}, 201);
      await acceptInBrowser(parent.id);
      step('Kind, Dienst und Elternzugang angelegt');

      // Staff on a phone, as on site.
      const staff = await browser.newContext({viewport: {width: 390, height: 844}, hasTouch: true, isMobile: true});
      const tab = await staff.newPage();
      await signInWithMfa(tab, director);
      await tab.goto(`${base}/servicebook/${setup.service}/attendance`);
      const attendance = tab.getByRole('tabpanel');
      await attendance.getByRole('button', {name: /^Alle/}).click();
      await attendance.getByLabel('Person suchen').fill(setup.name);
      await attendance.getByRole('button', {name: `Rückmeldung für ${setup.name} schreiben`}).click();
      const sheet = tab.getByRole('dialog');
      await sheet.getByRole('button', {name: 'Speichern und Eltern informieren'}).waitFor();
      assert.ok(await sheet.getByLabel('Für Eltern sichtbar').isChecked(), 'Typ „Rückmeldung Eltern“ ist für Eltern voreingestellt');
      await sheet.locator('.ProseMirror').click();
      await tab.keyboard.type(marker);
      await sheet.getByRole('button', {name: 'Speichern und Eltern informieren'}).click();
      await attendance.getByRole('button', {name: `Rückmeldung für ${setup.name} (1 vorhanden)`}).waitFor();
      step('Rückmeldung am Handy an der Anwesenheit geschrieben');

      const stored = () => django(`
  import json
  from django.db import connection
  from members.models import Event, ExportAudit
  from notifications.models import EmailDelivery, InboxItem
  from users.models import CustomUser
  parent = CustomUser.objects.get(email="${email}")
  events = list(Event.objects.filter(member_id=${setup.child}))
  with connection.cursor() as cursor:
      cursor.execute("SELECT notes, notes_encrypted FROM members_event WHERE member_id = %s", [${setup.child}])
      raw = " ".join(str(value) for row in cursor.fetchall() for value in row)
  secret = "toll geholfen"
  mails = list(EmailDelivery.objects.filter(user=parent, kind="parent_note"))
  items = list(InboxItem.objects.filter(kind="parent_note", recipients__user=parent))
  print(json.dumps({
      "events": [{"visible": e.parent_visible, "published": e.published_at is not None, "service": e.service_id} for e in events],
      "plain_in_db": secret in raw,
      "mails": len(mails), "text_in_mail": any(secret in json.dumps(m.context, ensure_ascii=False) for m in mails),
      "inbox": len(items), "text_in_inbox": any(secret in i.title for i in items),
      "audit": sorted(ExportAudit.objects.filter(object_id=${setup.child}, action__startswith="parent_note_").values_list("action", flat=True)),
  }))`);
      let state = stored();
      assert.deepEqual(state.events, [{visible: true, published: true, service: setup.service}], 'Eintrag am Dienst, für Eltern sichtbar');
      assert.equal(state.plain_in_db, false, 'Text liegt nur verschlüsselt in der Datenbank');
      assert.equal(state.mails, 1, 'Eine E-Mail an das Elternteil');
      assert.equal(state.inbox, 1, 'Eine Benachrichtigung (Push/Glocke) an das Elternteil');
      assert.equal(state.text_in_mail || state.text_in_inbox, false, 'Nachrichten enthalten den Text nicht');
      step('E-Mail und Benachrichtigung ohne Inhalt, Text verschlüsselt gespeichert');

      // The parent follows the link from the mail.
      const portal = await browser.newContext({viewport: {width: 390, height: 844}, hasTouch: true, isMobile: true});
      const portalPage = await portal.newPage();
      await portalPage.goto(base + '/login');
      await portalPage.fill('#username', email);
      await portalPage.fill('#password', PASSWORD);
      await portalPage.getByRole('button', {name: 'Anmelden', exact: true}).click();
      await portalPage.waitForURL(url => url.pathname.startsWith('/portal'));
      await portalPage.goto(`${base}/portal/rueckmeldungen?person=${setup.child}`);
      await portalPage.getByText(marker).waitFor();
      await portalPage.getByText(`E2E Knotenkunde ${run}`).waitFor();
      step('Elternteil liest die Rückmeldung im Portal');

      // Staff see the history in the profile; the text stays hidden until confirmed.
      await tab.goto(`${base}/members/${setup.child}?tab=events`);
      const entries = tab.getByRole('list', {name: 'Einträge'});
      await entries.getByText('Verschlüsselt · Einblenden wird protokolliert').waitFor();
      assert.equal(await entries.getByText(marker).count(), 0, 'Text ist ohne Bestätigung verborgen');
      // Sign-in counts as a confirmation for five minutes; age it as if the login were a while ago.
      const sessionKey = (await staff.cookies()).find(c => c.name === 'sessionid')?.value;
      django(`
  import json
  from importlib import import_module
  from django.conf import settings
  from users.mfa import REAUTH_KEY
  session = import_module(settings.SESSION_ENGINE).SessionStore(session_key="${sessionKey}")
  session[REAUTH_KEY] = session[REAUTH_KEY] - 3600
  session.save()
  print(json.dumps(True))`);
      await entries.getByRole('button', {name: /^Text vom .* einblenden$/}).click();
      const stepUp = tab.getByRole('dialog', {name: 'Aktion bestätigen'});
      await stepUp.locator('#step-up-password').fill(PASSWORD);
      if (await stepUp.locator('#step-up-code').count()) await stepUp.locator('#step-up-code').fill(freshCode(director));
      await stepUp.getByRole('button', {name: 'Bestätigen', exact: true}).click();
      await entries.getByText(marker).waitFor();
      assert.deepEqual(stored().audit, ['parent_note_change', 'parent_note_view'], 'Schreiben und Einblenden protokolliert');
      step('Betreuende blenden den Text im Profil nach Bestätigung ein (protokolliert)');

      // Changes in the first minute (typos) are not marked; edit as if it were later.
      django(`
  import json
  from datetime import timedelta
  from django.db.models import F
  from members.models import Event
  Event.objects.filter(member_id=${setup.child}).update(published_at=F("published_at") - timedelta(minutes=10))
  print(json.dumps(True))`);
      await entries.getByRole('button', {name: /^Eintrag vom .* bearbeiten$/}).click();
      await sheet.getByRole('button', {name: 'Speichern', exact: true}).waitFor();
      await sheet.locator('.ProseMirror').click();
      await tab.keyboard.press('ControlOrMeta+A');
      await tab.keyboard.type(edited);
      await sheet.getByRole('button', {name: 'Speichern', exact: true}).click();
      await sheet.waitFor({state: 'detached'});
      state = stored();
      assert.equal(state.mails, 1, 'Bearbeiten schickt keine neue E-Mail');
      await portalPage.reload();
      await portalPage.getByText(edited).waitFor();
      await portalPage.getByText('· bearbeitet').waitFor();
      step('Rückmeldung bearbeitet, Eltern sehen die Änderung ohne neue Nachricht');

      await entries.getByRole('button', {name: /^Eintrag vom .* löschen$/}).click();
      await tab.getByRole('alertdialog').getByRole('button', {name: 'Ja, löschen'}).click()
        .catch(() => tab.getByRole('button', {name: 'Ja, löschen'}).click());
      await entries.waitFor({state: 'detached'});
      state = stored();
      assert.deepEqual(state.events, [], 'Eintrag gelöscht');
      assert.ok(state.audit.includes('parent_note_delete'), 'Löschen protokolliert');
      await portalPage.reload();
      await portalPage.getByText('Noch keine Rückmeldungen').waitFor();
      step('Rückmeldung gelöscht, das Portal ist wieder leer');
      await portal.close();
      await staff.close();
    }
    // --- 7. exercise attachments for department roles (#75) ---------------
    if (scenarios.includes('attachments')) {
      // Large enough that a slow path shows up; the budget covers loading and drawing in the viewer.
      const pdfSize = Number(process.env.JF_E2E_PDF_BYTES || 4 * 1024 * 1024);
      const budget = Number(process.env.JF_E2E_FILE_BUDGET_MS || 6000);
      const pdf = samplePdf(`E2E Knotenkunde ${run}`, pdfSize);
      const pdfPath = path.join(demoDir, `e2e-anhang-${run}.pdf`);
      fs.writeFileSync(pdfPath, pdf);
      const setup = django(`
  import io
  import json
  from datetime import timedelta
  from django.contrib.contenttypes.models import ContentType
  from django.core.files.base import ContentFile
  from django.utils import timezone
  from PIL import Image
  from departments.models import Department
  from jf_manager_backend.private_media import private_media_url
  from members.attachment_links import preview_url
  from members.models import Attachment
  from training.models import TrainingBlock, TrainingMedia, TrainingSession
  own, foreign = Department.objects.order_by("pk")[:2]
  with open(${JSON.stringify(pdfPath)}, "rb") as handle:
      pdf = handle.read()
  def exercise(department, title):
      session = TrainingSession.objects.create(title=title, date=timezone.localdate() + timedelta(days=3),
          start_time="18:00", end_time="20:00", department=department, status="published")
      block = TrainingBlock.objects.create(session=session, title="Knotenkunde ${run}",
          content="<p>Mastwurf und Kreuzknoten</p>", duration_minutes=30)
      owner = ContentType.objects.get_for_model(block)
      attachment = Attachment.objects.create(content_type=owner, object_id=block.pk, name="Knotenkunde ${run}.pdf",
          file=ContentFile(pdf, name="knotenkunde.pdf"))
      image = io.BytesIO()
      Image.new("RGB", (64, 32), (200, 30, 30)).save(image, "PNG")
      media = TrainingMedia.objects.create(content_type=owner, object_id=block.pk, original_filename="skizze.png",
          file=ContentFile(image.getvalue(), name="skizze.png"))
      return {"session": session.pk, "block": block.pk, "attachment": attachment.pk,
          "preview": preview_url(attachment), "media": private_media_url("training", media.pk)}
  print(json.dumps({"own": exercise(own, "E2E Anhänge ${run}"), "foreign": exercise(foreign, "E2E Fremd ${run}")}))`);
      fs.unlinkSync(pdfPath);

      /** Status and bytes of a file address for the given browser context (its own cookies). */
      const fetchFile = async (context, route) => {
        const response = await context.request.get(new URL(route, base).href, {maxRedirects: 0});
        return {status: response.status(), body: await response.body(), type: response.headers()['content-type']};
      };
      const isPdf = body => body.subarray(0, 5).toString('latin1') === '%PDF-';
      const assertNoFile = (result, who) => {
        assert.ok([401, 403, 404].includes(result.status), `${who}: Status ${result.status}, erwartet 401/403/404`);
        assert.ok(!isPdf(result.body) && !result.body.subarray(0, 4).equals(Buffer.from([0x89, 0x50, 0x4e, 0x47])),
          `${who}: keine Dateibytes`);
      };

      // The links themselves grant nothing.
      const anonymous = await browser.newContext();
      for (const route of [setup.own.preview, setup.own.media, `/api/v1/attachments/${setup.own.attachment}/download/`]) {
        assertNoFile(await fetchFile(anonymous, route), `Anonym ${route}`);
      }
      await anonymous.close();
      step('Anhang-Links liefern ohne Anmeldung keine Datei');

      const outsider = roleAccount('ohne-uebungsrecht', '', ['members.view_member']);
      const outsiderContext = await browser.newContext();
      await signInWithMfa(await outsiderContext.newPage(), outsider);
      for (const route of [setup.own.preview, setup.own.media]) {
        assertNoFile(await fetchFile(outsiderContext, route), `Ohne Übungsrecht ${route}`);
      }
      await outsiderContext.close();
      step('Rolle ohne Übungsrecht erhält die Datei auch mit gültigem Link nicht');

      const roles = [
        // As configured in #75: the Betreuer template plus "Übungsanhänge" (read).
        {tag: 'betreuer', label: 'Betreuer', spec: 'supervisor', extra: ['training.view_trainingmedia']},
        {tag: 'jugendleiter', label: 'Jugendleiter', spec: 'youth_leader', extra: []},
        {tag: 'abteilungsjugendwart', label: 'Abteilungsjugendwart', spec: 'department_youth_director', extra: []},
      ];
      for (const role of roles) {
        const username = roleAccount(role.tag, role.spec, role.extra);
        const context = await browser.newContext({viewport: {width: 1280, height: 900}, acceptDownloads: true});
        const tab = await context.newPage();
        const failures = [];
        tab.on('response', response => {
          if (/\/api\/v1\/(private-media|attachment-preview)\//.test(response.url()) && !response.ok()) {
            failures.push(`${response.status()} ${response.url()}`);
          }
        });
        // CSP violations and pdf.js errors only show up in the console.
        tab.on('console', message => {
          if (message.type() === 'error' && /Content Security Policy|pdf/i.test(message.text())) failures.push(message.text().slice(0, 300));
        });
        await signInWithMfa(tab, username);

        // In the handout, as a trainer opens it before the service.
        await tab.goto(`${base}/training/sessions/${setup.own.session}/handout`);
        const link = tab.locator('.handout-attachments a', {hasText: `Knotenkunde ${run}.pdf`});
        await link.waitFor({timeout: 15000});
        const started = Date.now();
        await link.click();
        const viewer = tab.locator('.file-viewer');
        const outcome = await Promise.race([
          viewer.locator('.pdf__pages', {hasText: /^1 Seite$/}).waitFor({timeout: budget * 3}).then(() => 'ok'),
          viewer.getByText('Die Datei konnte nicht geladen werden', {exact: false}).waitFor({timeout: budget * 3})
            .then(() => 'error'),
          viewer.getByRole('alert').waitFor({timeout: budget * 3}).then(() => 'pdf-error'),
        ]).catch(() => 'timeout');
        assert.equal(outcome, 'ok', `${role.label}: PDF in der Vorschau (${outcome}; Fehler: ${failures.join(' | ') || 'keine'})`);
        // The page is actually drawn, not just counted.
        await tab.waitForFunction(() => {
          const canvas = document.querySelector('.file-viewer .pdf__page canvas');
          if (!canvas || !canvas.width) return false;
          const pixels = canvas.getContext('2d').getImageData(0, 0, canvas.width, canvas.height).data;
          for (let i = 0; i < pixels.length; i += 4) if (pixels[i] < 128 && pixels[i + 3] > 0) return true;
          return false;
        }, null, {timeout: budget});
        const shown = Date.now() - started;
        assert.ok(shown <= budget, `${role.label}: PDF nach ${shown} ms gezeichnet, Budget ${budget} ms`);
        step(`${role.label}: PDF aus dem Handout in der Vorschau gezeichnet (${shown} ms)`);

        const [download] = await Promise.all([
          tab.waitForEvent('download'),
          viewer.getByRole('link', {name: 'Herunterladen'}).click(),
        ]);
        assert.equal(download.suggestedFilename(), `Knotenkunde ${run}.pdf`, `${role.label}: Dateiname`);
        assert.equal(sha256(fs.readFileSync(await download.path())), sha256(pdf), `${role.label}: Download bytegleich`);
        await viewer.getByRole('button', {name: /close|schließen/i}).click().catch(() => tab.keyboard.press('Escape'));
        step(`${role.label}: Anhang heruntergeladen, Inhalt bytegleich`);

        // Every address the API hands out for this block, as the planner and the handout use them.
        const block = await (await context.request.get(`${base}/api/v1/training/blocks/${setup.own.block}/attachments/`)).json();
        assert.equal(block.length, 1, `${role.label}: Anhangsliste des Bausteins`);
        const fileUrl = new URL(block[0].file_url, base);
        assert.equal(fileUrl.origin, new URL(base).origin,
          `${role.label}: file_url zeigt auf ${fileUrl.origin}, die App läuft auf ${new URL(base).origin}`);
        const downloadStarted = Date.now();
        const viaApi = await fetchFile(context, fileUrl.pathname);
        const downloadTime = Date.now() - downloadStarted;
        assert.equal(viaApi.status, 200, `${role.label}: file_url ${viaApi.status}`);
        assert.equal(viaApi.type, 'application/pdf', `${role.label}: PDF wird als PDF ausgeliefert`);
        assert.equal(sha256(viaApi.body), sha256(pdf), `${role.label}: file_url bytegleich`);
        assert.ok(downloadTime <= budget, `${role.label}: Abruf ${downloadTime} ms, Budget ${budget} ms`);
        const direct = await fetchFile(context, `/api/v1/attachments/${setup.own.attachment}/download/`);
        assert.equal(direct.status, 200, `${role.label}: Download-Endpunkt ${direct.status}`);
        const image = await fetchFile(context, setup.own.media);
        assert.equal(image.status, 200, `${role.label}: Übungsbild ${image.status}`);
        assert.equal(image.type, 'image/png', `${role.label}: Übungsbild als PNG`);
        step(`${role.label}: alle Dateiadressen der API liefern die Datei (${downloadTime} ms)`);

        // Same role, other department: a valid link to a foreign exercise yields nothing.
        assertNoFile(await fetchFile(context, setup.foreign.preview), `${role.label} fremde Abteilung (Anhang)`);
        assertNoFile(await fetchFile(context, setup.foreign.media), `${role.label} fremde Abteilung (Bild)`);
        step(`${role.label}: Anhänge einer fremden Abteilung bleiben gesperrt`);
        await context.close();
      }
    }
  } finally {
    await browser.close();
  }
}

main().then(() => console.log('Alle E2E-Prüfungen bestanden.'), error => {
  console.error(error);
  process.exitCode = 1;
});
