#!/usr/bin/env node
/* Nur Entwicklung: Bilder für docs/handbook/administrators/sso.md.
 *
 * Richtet Keycloak und authentik so ein, wie es die Anleitung beschreibt: über die
 * Verwaltungsoberfläche, in einem leeren Realm bzw. mit eigenen Objekten. Danach
 * meldet sich ein Konto damit in JF-Manager an. Schlägt ein Schritt fehl, stimmt
 * die Anleitung nicht mehr. Aufruf: make sso-handbook (vorher make sso-up-app).
 * JF_SSO_IDP=keycloak|authentik beschränkt auf einen IdP.
 */
const { execFileSync } = require('node:child_process')
const fs = require('node:fs')
const os = require('node:os')
const path = require('node:path')
const { ROOT, launchChrome, request } = require('./lib.cjs')
const { APP, age, confirm, login, outlastMaxAge, seed } = require('./jf-login.cjs')

const logout = require('./jf-logout.cjs')

const CALLBACK = `${APP}/api/v1/auth/oidc/callback/`
const LOGOUT = `${APP}/api/v1/auth/oidc/backchannel-logout/`
const OUT = process.env.JF_SSO_SHOTS || path.join(ROOT, '../../docs/handbook/images')
const ADMIN_PASSWORD = 'nur-dev-admin'

const compose = (args, input) =>
  execFileSync('docker', ['compose', '--profile', 'app', 'exec', '-T', ...args], { cwd: ROOT, encoding: 'utf8', input, stdio: ['pipe', 'pipe', 'pipe'] })

/** Bild aufnehmen; `marks` werden umrandet, damit die Anleitung darauf verweisen kann. */
async function shot(page, name, marks = [], target = page) {
  await page.mouse.move(0, 0)
  await page.addStyleTag({ content: '.pf-v5-c-alert-group { opacity: 0 !important; }' }) // Erfolgsmeldungen von Keycloak
  await page.waitForTimeout(900)
  for (const mark of marks) {
    const box = await mark.boundingBox()
    if (!box) throw new Error(`${name}: markiertes Element fehlt`)
    await page.evaluate(({ x, y, width, height }) => {
      const frame = document.createElement('div')
      frame.className = 'handbook-mark'
      // Als Popover liegt der Rahmen auch über modalen Dialogen.
      frame.popover = 'manual'
      frame.style.cssText = `inset:auto;left:${x - 6}px;top:${y - 6}px;width:${width + 12}px;height:${height + 12}px;margin:0;padding:0;background:none;border:3px solid #d4351c;border-radius:8px;box-sizing:border-box`
      document.body.append(frame)
      frame.showPopover()
    }, box)
  }
  await target.screenshot({ path: path.join(OUT, `sso-${name}.png`) })
  await page.evaluate(() => document.querySelectorAll('.handbook-mark').forEach(mark => mark.remove()))
  console.log(`Bild sso-${name}.png`)
}

// ---------------------------------------------------------------- Keycloak

const REALM = 'feuerwehr'
const kcadm = (args, input) => compose(['keycloak', '/opt/keycloak/bin/kcadm.sh', ...args, '--config', '/tmp/kcadm.config'], input)

/** Leerer Realm nur mit Gruppen und Testkonten; alles Weitere entsteht in der Oberfläche. */
function prepareRealm() {
  kcadm(['config', 'credentials', '--server', 'http://localhost:8080', '--realm', 'master', '--user', 'admin', '--password', ADMIN_PASSWORD])
  try { kcadm(['delete', `realms/${REALM}`]) } catch { /* erster Lauf */ }
  const source = JSON.parse(fs.readFileSync(path.join(ROOT, 'keycloak/realm-jf-dev.json'), 'utf8'))
  const users = source.users.map(user => ({ ...user, id: user.id.replace(/^0{8}/, '00000001') }))
  kcadm(['create', 'realms', '-f', '-'], JSON.stringify({ realm: REALM, enabled: true, displayName: 'Feuerwehr Musterstadt', groups: source.groups, users }))
  // Ein eigenes Verwaltungskonto, sonst steht die Warnung zum Startkonto in jedem Bild.
  if (kcadm(['get', 'users', '-r', 'master', '-q', 'username=verwaltung']).includes('"verwaltung"')) return
  kcadm(['create', 'users', '-r', 'master', '-s', 'username=verwaltung', '-s', 'enabled=true', '-s', 'email=verwaltung@example.org', '-s', 'emailVerified=true', '-s', 'firstName=Vera', '-s', 'lastName=Waltung'])
  kcadm(['set-password', '-r', 'master', '--username', 'verwaltung', '--new-password', ADMIN_PASSWORD])
  kcadm(['add-roles', '-r', 'master', '--uusername', 'verwaltung', '--rolename', 'admin'])
}

async function keycloak(browser) {
  prepareRealm()
  const context = await browser.newContext({ locale: 'de-DE', viewport: { width: 1280, height: 900 } })
  const page = await context.newPage()
  page.setDefaultTimeout(15000)
  const main = page.locator('main')
  const button = name => main.getByRole('button', { name, exact: true })
  const open = async route => {
    await page.goto(`https://keycloak.localhost/admin/master/console/#/${REALM}/${route}`)
    await page.reload() // nur der Teil nach # ändert sich, das lädt die Seite sonst nicht neu
    await page.waitForTimeout(1500)
  }
  const field = id => main.locator(`[id="${id}"]`)
  const toggle = id => main.locator('label.pf-v5-c-switch', { has: page.locator(`[id="${id}"]`) })
  // Formularzeile samt Beschriftung
  const group = locator => locator.locator('xpath=ancestor::div[contains(concat(" ", @class, " "), " pf-v5-c-form__group ")][1]')

  await open('clients')
  await page.fill('#username', 'verwaltung')
  await page.fill('#password', ADMIN_PASSWORD)
  await page.keyboard.press('Enter')
  await main.getByText('Create client').waitFor()

  // 1. Client
  await open('clients/add-client')
  await field('clientId').fill('jf-manager')
  await field('name').fill('JF-Manager')
  await button('Next').click()
  await toggle('kc-authentication').click()
  await toggle('kc-pkce-required-switch').click()
  await main.getByText('S256').waitFor()
  await shot(page, 'keycloak-client', [group(field('kc-authentication')), group(field('kc-flow-standard')), group(field('kc-pkce-required-switch')), group(main.getByText('S256'))])
  await button('Next').click()
  await page.getByTestId('redirectUris0').fill(CALLBACK)
  await shot(page, 'keycloak-redirect', [group(page.getByTestId('redirectUris0'))])
  await button('Save').click()
  await main.getByRole('tab', { name: 'Credentials' }).click()
  await main.getByText('Client Secret', { exact: true }).first().waitFor()
  await shot(page, 'keycloak-secret', [group(main.getByText('Client Secret', { exact: true }).first())])

  // Abmeldung an JF-Manager melden
  await main.getByRole('tab', { name: 'Settings' }).click()
  await field('logout-settings').waitFor()
  if (await field('kc-frontchannelLogout-switch').isChecked()) await toggle('kc-frontchannelLogout-switch').click()
  await page.getByTestId('backchannelLogoutUrl').fill(LOGOUT)
  if (!(await field('backchannelLogoutSessionRequired').isChecked())) throw new Error('Keycloak: Backchannel logout session required ist ab Werk aus')
  await field('backchannelLogoutSessionRequired').scrollIntoViewIfNeeded()
  await field('logout-settings').evaluate(element => element.scrollIntoView({ block: 'start' }))
  await shot(page, 'keycloak-logout', [group(field('kc-frontchannelLogout-switch')), group(page.getByTestId('backchannelLogoutUrl')), group(field('backchannelLogoutSessionRequired'))])
  await page.getByTestId('settings-save').click()
  await page.getByText(/successfully updated/i).first().waitFor()

  // 2. Gruppen
  await main.getByRole('tab', { name: 'Client scopes' }).click()
  await main.getByRole('link', { name: 'jf-manager-dedicated' }).click()
  await button('Configure a new mapper').click()
  await page.getByText('Group Membership', { exact: true }).click()
  await field('name').fill('groups')
  await field('config.claim🍺name').fill('groups')
  await toggle('full.path').click()
  await shot(page, 'keycloak-groups', [group(field('config.claim🍺name')), group(field('full.path')), group(field('id.token.claim'))])
  await button('Save').click()
  await main.getByText('Add mapper').waitFor() // sonst springt die Oberfläche später dorthin zurück

  // 3. Stufen
  await open('realm-settings')
  const loaRow = async (index, name, level) => {
    await main.getByTestId('attributes.acr🍺loa🍺map-add-row').click()
    await main.getByTestId('attributes.acr🍺loa🍺map-acr').nth(index).fill(name)
    await main.getByTestId('attributes.acr🍺loa🍺map-loa').nth(index).fill(level)
  }
  await loaRow(0, 'aal1', '1')
  await loaRow(1, 'aal2', '2')
  await main.getByTestId('attributes.acr🍺loa🍺map-add-row').scrollIntoViewIfNeeded()
  await shot(page, 'keycloak-loa', [group(main.getByTestId('attributes.acr🍺loa🍺map-acr').first())])
  await button('Save').click()
  await page.getByText(/successfully updated/i).first().waitFor()

  // 4. Anmelde-Flow
  const dialog = page.getByRole('dialog')
  const row = name => main.locator('table tr', { has: page.getByTestId(name) }).last()
  const add = async (parent, what) => {
    const item = page.getByRole('menuitem', { name: what })
    // Die Tabelle lädt nach jeder Änderung neu und schließt dabei ein offenes Menü.
    for (let i = 0; i < 5 && !(await item.isVisible()); i++) {
      await page.getByTestId(`${parent}-edit-dropdown`).click()
      await page.waitForTimeout(500)
    }
    await item.click()
  }
  const pick = async name => {
    await dialog.getByRole('textbox').first().fill(name)
    await page.keyboard.press('Enter')
    await dialog.getByText(name, { exact: true }).first().click()
    await dialog.getByRole('button', { name: 'Add', exact: true }).click()
    await dialog.waitFor({ state: 'hidden' })
    await page.waitForTimeout(1000)
  }
  const nameFlow = async name => {
    await dialog.locator('#name').fill(name)
    await page.getByTestId('modal-add').click()
    await dialog.waitFor({ state: 'hidden' })
    await page.waitForTimeout(1000)
  }
  const need = async (name, requirement) => {
    await row(name).getByRole('button', { name: 'Disabled' }).click()
    await page.getByRole('option', { name: requirement }).click()
    await row(name).getByRole('button', { name: requirement }).waitFor()
    await page.waitForTimeout(1000)
  }
  const LOA = 'Condition - Level of Authentication'
  const level = async (name, value, maxAge, form) => {
    await add('Anmeldung', 'Add sub-flow')
    await nameFlow(name)
    await need(name, 'Conditional')
    await add(name, 'Add condition')
    await pick(LOA)
    await need(LOA, 'Required')
    await row(LOA).getByLabel('Settings').click()
    await page.getByTestId('alias').fill(name)
    await page.getByTestId('loa-condition-level').fill(value)
    await page.getByTestId('loa-max-age').fill(maxAge)
    if (value === '2') await shot(page, 'keycloak-condition', [page.getByTestId('loa-condition-level'), page.getByTestId('loa-max-age')])
    await page.getByTestId('save').click()
    await dialog.waitFor({ state: 'hidden' })
    await add(name, 'Add execution')
    await pick(form)
    // Das Passwortformular ist von sich aus „Required“ und hat dann keine Auswahl.
    if (await row(form).getByRole('button', { name: 'Disabled' }).count()) await need(form, 'Required')
  }
  await open('authentication/flows/create')
  await field('alias').fill('jf-manager-anmeldung')
  await button('Create').click()
  await button('Add execution').first().click()
  await pick('Cookie')
  await need('Cookie', 'Alternative')
  await button('Add sub-flow').click()
  await nameFlow('Anmeldung')
  await need('Anmeldung', 'Alternative')
  await level('Stufe 1', '1', '36000', 'Username Password Form')
  await level('Stufe 2', '2', '0', 'OTP Form')
  await page.setViewportSize({ width: 1280, height: 1100 })
  await shot(page, 'keycloak-flow')
  await page.setViewportSize({ width: 1280, height: 900 })

  // 5. Flow nur für diesen Client
  await open('clients')
  await main.getByRole('link', { name: 'jf-manager' }).click()
  await main.getByRole('tab', { name: 'Advanced' }).click()
  const override = field('authenticationFlowBindingOverrides.browser')
  await override.click()
  await page.getByRole('option', { name: 'jf-manager-anmeldung' }).click()
  await override.scrollIntoViewIfNeeded()
  await shot(page, 'keycloak-override', [group(override)])
  await page.getByTestId('OIDCAuthFlowOverrideSave').click()
  await page.getByText(/successfully updated/i).first().waitFor()
  await context.close()

  const [client] = JSON.parse(kcadm(['get', 'clients', '-r', REALM, '-q', 'clientId=jf-manager']))
  return { issuer: `https://keycloak.localhost/realms/${REALM}`, secret: client.secret, clientId: 'jf-manager' }
}

// ---------------------------------------------------------------- authentik

const SLUG = 'jugendfeuerwehr'
const NAMES = { mapping: 'E-Mail für JF-Manager', provider: 'JF-Manager Anmeldung', app: 'JF-Manager' }

const api = async (route, options = {}) => {
  const { status, json } = await request(`https://authentik.localhost/api/v3/${route}`, { ...options, headers: { Authorization: 'Bearer nur-dev-api-token' } })
  if (status >= 400) throw new Error(`authentik ${route}: ${status}`)
  return json
}
/** Objekte des vorigen Laufs entfernen; nur die hier angelegten Namen. */
async function prepareAuthentik() {
  for (const [route, key, match] of [
    ['core/applications/', 'slug', item => item.slug === SLUG],
    ['providers/oauth2/', 'pk', item => item.name === NAMES.provider],
    ['propertymappings/provider/scope/', 'pk', item => item.name === NAMES.mapping],
  ]) {
    const { results } = await api(`${route}?page_size=100`)
    for (const item of results.filter(match)) await api(`${route}${item[key]}/`, { method: 'DELETE' })
  }
}

async function authentik(browser) {
  await prepareAuthentik()
  const context = await browser.newContext({ locale: 'de-DE', viewport: { width: 1280, height: 1100 } })
  const page = await context.newPage()
  page.setDefaultTimeout(15000)
  const dialog = page.locator('dialog[open]').last()
  const row = name => dialog.locator(`ak-form-element-horizontal[name="${name}"]`)
  const next = () => dialog.getByRole('button', { name: 'Weiter' }).click()
  const open = async route => {
    await page.goto(`https://authentik.localhost/if/admin/${route}`)
    await page.waitForTimeout(1500)
  }

  await open('core/property-mappings')
  await page.locator('ak-stage-identification input[name=uidField]:visible').fill('akadmin')
  await page.keyboard.press('Enter')
  await page.locator('ak-stage-password input[name=password]:visible').fill(ADMIN_PASSWORD)
  await page.keyboard.press('Enter')

  // 1. E-Mail-Mapping
  await page.getByRole('button', { name: 'New Property Mapping' }).click()
  await dialog.getByText('Umfang Zuordnung').first().click()
  await row('name').locator('input').fill(NAMES.mapping)
  await row('scopeName').locator('input').fill('email')
  await row('expression').locator('.cm-content').click()
  await page.keyboard.insertText('return {"email": request.user.email, "email_verified": True}')
  await shot(page, 'authentik-email', [row('name'), row('scopeName'), row('expression')], dialog)
  await dialog.getByRole('button', { name: 'Create' }).click()
  await dialog.waitFor({ state: 'hidden' })

  // 2. Anwendung mit Provider
  await open('core/applications')
  await page.getByRole('button', { name: 'Neue Anwendung', exact: true }).click()
  await row('name').locator('input').fill(NAMES.app)
  await row('slug').locator('input').fill(SLUG)
  await shot(page, 'authentik-app', [row('name'), row('slug')], dialog)
  await next()
  await dialog.getByText('OAuth2/OpenID Anbieter').first().click()
  await next()
  await row('name').locator('input').fill(NAMES.provider)
  await row('authorizationFlow').locator('input').first().click()
  await page.getByText(/implicit-consent/).last().click()
  for (const grant of ['implicit', 'hybrid', 'refresh_token', 'client_credentials', 'password', 'urn:ietf:params:oauth:grant-type:device_code']) {
    await row('grantTypes').locator(`input[name="${grant}"]`).uncheck({ force: true })
  }
  await row('redirectUris').getByRole('button', { name: 'Eintrag hinzufügen' }).click()
  await row('redirectUris').locator('input[name=url]').fill(CALLBACK)
  await row('redirectUris').locator('input[name=url]').press('Tab')
  await row('grantTypes').evaluate(element => element.scrollIntoView({ block: 'start' }))
  await shot(page, 'authentik-redirect', [row('redirectUris').locator('input[name=url]')], dialog)
  await row('logoutUri').locator('input').fill(LOGOUT)
  await row('logoutUri').locator('input').press('Tab')
  await row('logoutUri').evaluate(element => element.scrollIntoView({ block: 'center' }))
  await shot(page, 'authentik-logout', [row('logoutUri')], dialog)
  // Erst jetzt: authentik erzeugt beide Werte neu, sobald die Logout URI eingetragen wird.
  const clientId = await row('clientId').locator('input').inputValue()
  const secret = await row('clientSecret').locator('input').inputValue()
  // Geheimnisse gehören auch als Wegwerfwert nicht ins Handbuch.
  await row('clientSecret').locator('input').evaluate(input => { input.style.webkitTextSecurity = 'disc' })
  await row('name').evaluate(element => element.scrollIntoView({ block: 'start' }))
  await shot(page, 'authentik-provider', [row('authorizationFlow'), row('clientId'), row('clientSecret')], dialog)
  await dialog.getByText('Erweiterte Protokolleinstellungen').first().click()
  const mappings = row('propertyMappings')
  await mappings.getByText("OpenID 'email'").last().waitFor()
  await mappings.scrollIntoViewIfNeeded()
  await mappings.getByText("OpenID 'email'").last().click()
  await mappings.getByRole('button').nth(3).click()
  await mappings.getByRole('searchbox', { name: 'Suche Verfügbare Scopes' }).fill(NAMES.mapping)
  await mappings.getByText(NAMES.mapping, { exact: true }).click()
  await mappings.getByRole('button').nth(0).click()
  await shot(page, 'authentik-scopes', [mappings], dialog)
  await next()
  await next()
  await dialog.getByRole('button', { name: 'Anwendung erstellen' }).click()
  await page.waitForTimeout(2500)

  // 3. Zweiter Faktor bei jeder Anmeldung
  await open('flow/stages')
  await page.locator('tr', { hasText: 'default-authentication-mfa-validation' }).first().locator('button[aria-label="Edit Stage"]').click()
  await shot(page, 'authentik-stage', [row('lastAuthThreshold')], dialog)

  // 4. Sitzungsdauer: authentik meldet auch abgelaufene Sitzungen
  await open('flow/stages')
  await page.locator('tr', { hasText: 'default-authentication-login' }).first().locator('button[aria-label="Edit Stage"]').click()
  await row('sessionDuration').locator('input').fill('days=30')
  console.log(`authentik: Feld „${(await row('sessionDuration').innerText()).split('\n')[0]}“`)
  await shot(page, 'authentik-sitzung', [row('sessionDuration')], dialog)
  await context.close()
  return { issuer: `https://authentik.localhost/application/o/${SLUG}/`, secret, clientId }
}

// --------------------------------------------------------------- JF-Manager

/** Mit der eben eingerichteten Verbindung anmelden, bestätigen und die Einstellungen zeigen. */
async function jfManager(browser, provider, connection) {
  seed(provider, 'provider', { JF_SSO_ISSUER: connection.issuer, JF_SSO_CLIENT_ID: connection.clientId, JF_SSO_CLIENT_SECRET: connection.secret })
  const user = provider === 'keycloak' ? 'kc.admin' : 'ak.admin'
  const context = await browser.newContext({ locale: 'de-DE', viewport: { width: 1280, height: 1000 } })
  const { page, asked, outcome } = await login(context, provider, user)
  if (outcome !== 'angemeldet' || !asked.includes('code')) throw new Error(`${provider}: ${outcome}, gefragt: ${asked.join('+')}`)
  console.log(`${provider}: ${user} angemeldet, gefragt: ${asked.join('+')}`)

  await page.goto(`${APP}/settings/oidc`)
  const issuer = page.locator('#oidc_issuer_url')
  await issuer.waitFor()
  if (provider === 'keycloak') await shot(page, 'jf-adressen', [], page.locator('.oidc-addresses'))
  await page.getByRole('button', { name: 'Testen' }).click()
  await page.getByText('Discovery erfolgreich').waitFor()
  await issuer.evaluate(element => element.scrollIntoView({ block: 'center' }))
  await shot(page, `jf-${provider}`)
  const factor = page.locator('fieldset.mfa-fields')
  await factor.scrollIntoViewIfNeeded()
  await shot(page, `jf-${provider}-faktor`, [], factor)
  if (provider === 'keycloak') {
    const mapping = page.getByText('Gruppen-Mapping', { exact: true }).last()
    await mapping.evaluate(element => element.scrollIntoView({ block: 'start' }))
    await shot(page, 'jf-gruppen')
  }

  await age(context, '_reauthenticated_at', 3600)
  await outlastMaxAge(page)
  await page.goto(`${APP}/settings/security`)
  await page.locator('#config-mfa_reverify_seconds').fill('10')
  await page.getByRole('button', { name: 'Speichern' }).click()
  await page.getByText('Aktion bestätigen').waitFor()
  if (provider === 'keycloak') await shot(page, 'jf-bestaetigen')
  const step = await confirm(page, user)
  if (step.error || !step.asked.includes('code')) throw new Error(`${provider}: Bestätigung ${step.error}, gefragt: ${step.asked.join('+')}`)
  console.log(`${provider}: Bestätigung, gefragt: ${step.asked.join('+')}`)

  await logout[provider].signOut(page, REALM)
  const ended = await logout.secondsUntilEnd(context, logout[provider].wait)
  if (ended === null) throw new Error(`${provider}: Sitzung besteht nach der Abmeldung weiter`)
  console.log(`${provider}: Sitzung nach der Abmeldung beendet`)
  await context.close()

  if (provider !== 'keycloak') return
  const visitor = await browser.newContext({ locale: 'de-DE', viewport: { width: 1280, height: 900 } })
  const start = await visitor.newPage()
  await start.goto(`${APP}/login`)
  await start.getByRole('button', { name: /Mit Keycloak anmelden/ }).waitFor()
  await shot(start, 'jf-anmeldung', [start.getByRole('button', { name: /Mit Keycloak anmelden/ })])
  await visitor.close()
}

/** Offene Seiten festhalten, bevor der Browser mit dem Fehler endet. */
async function showFailure(browser, error) {
  const pages = browser.contexts().flatMap(context => context.pages())
  for (const [index, page] of pages.entries()) await page.screenshot({ path: path.join(os.tmpdir(), `sso-handbuch-fehler-${index}.png`) }).catch(() => {})
  console.error(`Bilder der offenen Seiten: ${os.tmpdir()}/sso-handbuch-fehler-*.png`)
  throw error
}

async function main() {
  const browser = await launchChrome()
  const setups = Object.entries({ keycloak, authentik }).filter(([name]) => !process.env.JF_SSO_IDP || process.env.JF_SSO_IDP === name)
  // Die Anmeldedienste unabhängig voneinander, JF-Manager hat nur eine OIDC-Einstellung.
  const connections = await Promise.all(setups.map(([, setup]) => setup(browser))).catch(error => showFailure(browser, error))
  for (const [index, [name]] of setups.entries()) await jfManager(browser, name, connections[index]).catch(error => showFailure(browser, error))
  await browser.close()
}
main().catch(error => { console.error(error.message); process.exit(1) })
