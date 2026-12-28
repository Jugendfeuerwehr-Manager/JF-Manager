#!/usr/bin/env node
/* Nur Entwicklung: SSO mit dem Einrichtungsassistenten einrichten, gegen echte Identity Provider.
 *
 * Ein lokales Verwaltungskonto beginnt mit leeren Einstellungen, macht unterwegs typische
 * Fehler, meldet sich zur Probe an, gibt den zweiten Faktor ab und schaltet SSO ein.
 * Aufruf: make sso-test. JF_SSO_IDP=keycloak|authentik beschränkt auf einen IdP.
 */
const fs = require('node:fs')
const os = require('node:os')
const path = require('node:path')
const { PASSWORD, answerPrompts, launchChrome, otpCode } = require('./lib.cjs')
const { APP, django, login, outlastMaxAge, report, result, seed } = require('./jf-login.cjs')

const ADMIN = 'einrichtung'
const CONNECTIONS = {
  keycloak: { issuer: 'https://keycloak.localhost/realms/jf-dev', clientId: 'jf-manager', secret: 'nur-dev-client-secret' },
  authentik: { issuer: 'https://authentik.localhost/application/o/jf-manager/', clientId: 'jf-manager', secret: 'nur-dev-client-secret' },
}
// Ein eben geöffnetes Fenster hat noch keine Adresse.
const inApp = url => url.startsWith(`${APP}/`) && !new URL(url).pathname.startsWith('/api/')
const noShot = async () => {}

/** Leere OIDC-Einstellungen und ein lokales Verwaltungskonto mit zweitem Faktor. */
function prepare(provider) {
  seed(provider, 'local')
  const out = django(`
from django.contrib.auth import get_user_model
from django.utils import timezone
from settings_manager.models import OIDCConfig, SecurityPolicy
from users.models import MFADevice
OIDCConfig.objects.all().delete()
SecurityPolicy.objects.create(pk=1, step_up_max_age_seconds=900)
user, _ = get_user_model().objects.get_or_create(username="${ADMIN}", defaults={"email": "einrichtung@example.org"})
user.is_superuser = user.is_staff = True
user.set_password("${PASSWORD}")
user.save()
MFADevice.objects.filter(user=user).delete()
MFADevice.objects.create(user=user, secret="JJDEIRKWJ5KFAU2FINJEKVBQGEZDGNBV", confirmed_at=timezone.now())
print("JF_READY")`)
  if (!out.includes('JF_READY')) throw new Error(out)
}

/** Konten, Rollen und gespeicherter Modus, direkt aus der Datenbank. */
function state() {
  const out = django(`
import json
from django.contrib.auth import get_user_model
from departments.models import RoleGrant
from settings_manager.models import OIDCConfig
config = OIDCConfig.get_or_create_default()
print("STATE" + json.dumps({"accounts": get_user_model().objects.count(), "grants": RoleGrant.objects.count(), "mode": config.mfa_mode, "enabled": config.enabled}))`)
  return JSON.parse(out.match(/STATE(.*)/)[1])
}

async function signIn(context) {
  const page = await context.newPage()
  page.setDefaultTimeout(15000)
  await page.goto(`${APP}/login`)
  await page.locator('#username').fill(ADMIN)
  await page.locator('#password').fill(PASSWORD)
  await page.getByRole('button', { name: 'Anmelden', exact: true }).click()
  await page.locator('#mfa-code').fill(await otpCode(ADMIN))
  await page.getByRole('button', { name: 'Bestätigen', exact: true }).click()
  await page.waitForURL(url => !url.pathname.startsWith('/login'))
  return page
}

/** Knopf drücken, im neuen Fenster anmelden, auf das Ergebnis warten. */
async function trial(page, button, user) {
  const start = page.getByRole('button', { name: button })
  await start.waitFor()
  await page.waitForFunction(element => !element.disabled, await start.elementHandle(), { timeout: 20000 })
  const [popup] = await Promise.all([page.context().waitForEvent('page'), start.click()])
  const asked = await answerPrompts(popup, user, inApp)
  for (let i = 0; i < 50 && !popup.isClosed(); i++) await page.waitForTimeout(100)
  return { asked, closed: popup.isClosed() }
}

const next = page => page.getByRole('button', { name: 'Weiter', exact: true }).click()
const heading = (page, name) => page.getByRole('heading', { name: new RegExp(`Schritt \\d von 7: ${name}`) }).waitFor()

async function runWizard(page, provider, connection, { shot = noShot, mistakes = true, group = 'jf-jugendwart' } = {}) {
  const user = provider === 'keycloak' ? 'kc.admin' : 'ak.admin'
  const before = state()
  await page.goto(`${APP}/settings/oidc/setup`)
  await heading(page, 'Anmeldedienst')
  await page.locator(`input[value="${provider}"]`).check()
  await shot(page, `jf-${provider}-auswahl`)
  await next(page)
  await heading(page, 'Dort anlegen')
  report(`${provider} Assistent nennt die Adressen`, (await page.locator('#sso_callback').inputValue()) === `${APP}/api/v1/auth/oidc/callback/` && (await page.locator('#sso_logout').inputValue()) === `${APP}/api/v1/auth/oidc/backchannel-logout/`)
  await shot(page, `jf-${provider}-anleitung`)
  await next(page)
  await heading(page, 'Verbindung')

  const save = async secret => {
    await page.locator('#sso_issuer').fill(connection.issuer)
    await page.locator('#sso_client_id').fill(connection.clientId)
    await page.locator('#sso_client_secret').fill(secret)
    await page.getByRole('button', { name: 'Prüfen und speichern' }).click()
    await heading(page, 'Probeanmeldung')
  }
  if (mistakes) {
    await page.locator('#sso_issuer').fill('https://keycloak.localhost/realms/gibt-es-nicht')
    await page.getByRole('button', { name: 'Dienst prüfen' }).click()
    await page.getByText(/Discovery-Dokument konnte nicht/).waitFor()
    report(`${provider} falsche Issuer URL fällt auf`, true)
    await save('falsch')
    await trial(page, 'Probeanmeldung starten', user)
    await page.getByText(/Meist ist das Client Secret falsch/).waitFor()
    report(`${provider} falsches Secret wird erklärt`, await page.getByRole('button', { name: 'Weiter', exact: true }).isDisabled())
    await page.getByRole('button', { name: /3\. Verbindung/ }).click()
    await heading(page, 'Verbindung')
  }
  await page.locator('#sso_issuer').fill(connection.issuer)
  await page.getByRole('button', { name: 'Dienst prüfen' }).click()
  await page.getByText('Issuer URL stimmt überein').waitFor()
  await shot(page, `jf-${provider}`)
  await save(connection.secret)

  const { closed } = await trial(page, /Probeanmeldung starten|Erneut probieren/, user)
  await page.getByText('Verbindung, Client ID und Secret stimmen').waitFor()
  const text = await page.locator('.claims-report').innerText()
  report(`${provider} Probeanmeldung mit Bericht`, closed && text.includes('neues Konto anlegen') && text.includes('jf-admin'), text.split('\n').filter(Boolean).slice(0, 8).join(' | '))
  await shot(page, `jf-${provider}-probe`)
  const after = state()
  report(`${provider} Probeanmeldung legt nichts an`, after.accounts === before.accounts && after.grants === before.grants && !after.enabled)

  await next(page)
  await heading(page, 'Gruppen')
  await page.getByRole('button', { name: 'jf-admin zuordnen' }).waitFor()
  // Die Zuordnungen der Entwicklungsumgebung sind mit den Einstellungen gelöscht worden.
  for (const [claim, department, role] of [[group, 'Wache 1', 'Abteilungsjugendwart'], ['jf-wache1', 'Wache 1', 'Betreuer'], ['jf-wache2', 'Wache 2', 'Inventarverwaltung']]) {
    await page.getByRole('button', { name: 'Zuordnung hinzufügen' }).click()
    const dialog = page.getByRole('dialog')
    await dialog.locator('#mapping-group').fill(claim)
    await dialog.locator('.p-select, .p-dropdown').first().click()
    await page.getByRole('option', { name: department, exact: true }).click()
    await dialog.locator('.p-multiselect').click()
    await page.getByRole('option', { name: new RegExp(role) }).first().click()
    await page.keyboard.press('Escape')
    await dialog.getByRole('button', { name: 'Hinzufügen' }).click()
    await dialog.waitFor({ state: 'hidden' })
  }
  report(`${provider} Zuordnung mit Warnung vor Verwaltungsrechten`, (await page.getByText('Vergibt Verwaltungsrechte').count()) === 1)
  await shot(page, `jf-${provider}-gruppen`)

  await next(page)
  await heading(page, 'Zweiter Faktor')
  await page.locator('#oidc_mfa_mode').selectOption(provider === 'keycloak' ? 'provider_acr' : 'provider_amr')
  await shot(page, `jf-${provider}-faktor`)
  await outlastMaxAge(page) // sonst antwortet der Dienst noch aus der Probeanmeldung
  const first = await trial(page, 'Erste Prüfung starten', user)
  await page.getByText('Erste Prüfung bestanden.').waitFor()
  const second = await trial(page, 'Zweite Prüfung starten', user)
  await page.getByText('Beide Prüfungen bestanden.').waitFor()
  await shot(page, `jf-${provider}-faktor-geprueft`)
  await page.getByRole('button', { name: 'Ja, beide Male' }).click()
  await page.getByRole('button', { name: 'Anmeldedienst prüfen lassen' }).click()
  await page.getByText('Gespeichert.', { exact: true }).waitFor()
  report(`${provider} zweiter Faktor nach zwei Prüfungen abgegeben`, first.asked.includes('code') && second.asked.includes('code') && state().mode !== 'local', `gefragt: ${first.asked.join('+')} / ${second.asked.join('+')}`)

  await next(page)
  await heading(page, 'Aktivieren')
  const enable = page.getByRole('button', { name: 'SSO einschalten' })
  await page.waitForFunction(element => !element.disabled, await enable.elementHandle())
  await shot(page, `jf-${provider}-aktivieren`)
  await enable.click()
  await page.getByText('SSO ist eingeschaltet.').first().waitFor()

  // Selten Nötiges steht nur im Formular; es darf die geprüften Angaben nicht verändern.
  await page.getByRole('link', { name: 'Zu den Einstellungen' }).click()
  await page.locator('#oidc_admin_group').fill('jf-admin')
  await page.getByRole('button', { name: 'Speichern', exact: true }).click()
  await page.getByText('OIDC Einstellungen gespeichert').waitFor()
  await page.reload()
  await page.locator('#oidc_admin_group').waitFor()
  const saved = state()
  report(`${provider} Formular speichert`, (await page.locator('#oidc_admin_group').inputValue()) === 'jf-admin' && saved.enabled && saved.mode !== 'local')
}

/** Bearbeitet das Token jemand oder fehlt der Faktor, wird nichts freigegeben. */
async function withoutFactor(page, provider) {
  await page.goto(`${APP}/settings/oidc/setup`)
  await page.getByRole('button', { name: /6\. Zweiter Faktor/ }).click()
  await page.locator('#oidc_mfa_mode').selectOption('local')
  await page.getByRole('button', { name: 'JF-Manager prüfen lassen' }).click()
  await page.getByText('Gespeichert.', { exact: true }).waitFor()
  await page.locator('#oidc_mfa_mode').selectOption('provider_amr')
  await trial(page, 'Erste Prüfung starten', 'ak.betreuer')
  await page.getByText('keinen zweiten Faktor bestätigt').waitFor()
  // Der Knopf fehlt in der Oberfläche; auch direkt nimmt der Server die Umstellung nicht an.
  const status = await page.evaluate(async () => {
    const token = document.cookie.match(/csrftoken[^=]*=([^;]+)/)?.[1] ?? ''
    return (await fetch('/api/v1/settings/oidc/', { method: 'PATCH', headers: { 'Content-Type': 'application/json', 'X-CSRFToken': token }, body: JSON.stringify({ mfa_mode: 'provider_amr' }) })).status
  })
  report(`${provider} ohne zweiten Faktor keine Abgabe`, state().mode === 'local' && status >= 400, `Antwort ${status}`)
}

async function main() {
  const browser = await launchChrome()
  for (const provider of Object.keys(CONNECTIONS).filter(name => !process.env.JF_SSO_IDP || process.env.JF_SSO_IDP === name)) {
    prepare(provider)
    const context = await browser.newContext({ locale: 'de-DE', viewport: { width: 1280, height: 1000 } })
    try {
      const page = await signIn(context)
      const shot = process.env.JF_SSO_SHOTS
        ? (target, name) => target.screenshot({ path: path.join(process.env.JF_SSO_SHOTS, `${name}.png`), fullPage: true })
        : undefined
      await runWizard(page, provider, CONNECTIONS[provider], { shot })
      const visitor = await browser.newContext({ locale: 'de-DE' })
      const user = provider === 'keycloak' ? 'kc.jugendwart' : 'ak.jugendwart'
      const { asked, outcome } = await login(visitor, provider, user)
      report(`${provider} echte Anmeldung danach`, outcome === 'angemeldet' && asked.includes('code'), `${outcome}, gefragt: ${asked.join('+')}`)
      await visitor.close()
      if (provider === 'authentik') await withoutFactor(await fresh(browser, context), provider)
    } catch (error) {
      report(provider, false, error.message.split('\n').slice(0, 3).join(' '))
      for (const [index, page] of context.pages().entries()) {
        const file = path.join(os.tmpdir(), `sso-assistent-${provider}-${index}.png`)
        await page.screenshot({ path: file, fullPage: true }).catch(() => {})
        if (fs.existsSync(file)) console.log(`Bild: ${file}`)
      }
    }
    await context.close()
  }
  await browser.close()
  result()
}

/** Neue Seite mit derselben JF-Sitzung, aber ohne Sitzung beim Anmeldedienst. */
async function fresh(browser, context) {
  const cookies = (await context.cookies()).filter(cookie => cookie.domain.endsWith('jf.localhost'))
  const other = await browser.newContext({ locale: 'de-DE', viewport: { width: 1280, height: 1000 } })
  await other.addCookies(cookies)
  const page = await other.newPage()
  page.setDefaultTimeout(15000)
  return page
}

module.exports = { prepare, runWizard, signIn }
if (require.main === module) main().catch(error => { console.error(error); process.exit(1) })
