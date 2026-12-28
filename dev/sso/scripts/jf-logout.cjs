#!/usr/bin/env node
/* Nur Entwicklung: Abmeldung beim Identity Provider beendet die Sitzung in JF-Manager.
 *
 * Eine Person ist in zwei Browsern angemeldet. Geprüft werden: Abmeldung in einem
 * davon, Deaktivieren des Kontos und (Keycloak) „alle Sitzungen abmelden“.
 * Aufruf: make sso-test. JF_SSO_IDP=keycloak|authentik beschränkt auf einen IdP.
 */
const { form, launchChrome, request, sleep } = require('./lib.cjs')
const { APP, login, report, result, seed, session } = require('./jf-login.cjs')

const signedIn = async context => {
  const page = await context.newPage()
  await page.goto(`${APP}/api/v1/auth/session/`)
  const state = await session(page)
  await page.close()
  return state.authenticated
}
/** Sekunden bis zum Ende der Sitzung; null, wenn sie nach `limit` Sekunden noch besteht. */
async function secondsUntilEnd(context, limit) {
  const start = Date.now()
  while (Date.now() - start < limit * 1000) {
    if (!(await signedIn(context))) return (Date.now() - start) / 1000
    await sleep(300)
  }
  return null
}

const keycloak = {
  // Der Versand folgt direkt auf die Abmeldung.
  user: 'kc.inventar', wait: 15,
  async admin(pathname, method = 'GET', body) {
    const token = (await request('https://keycloak.localhost/realms/master/protocol/openid-connect/token', form({
      grant_type: 'password', client_id: 'admin-cli', username: 'admin', password: 'nur-dev-admin',
    }))).json.access_token
    const response = await request(`https://keycloak.localhost/admin/realms/jf-dev${pathname}`, {
      method, headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' }, body: body && JSON.stringify(body),
    })
    if (response.status >= 300) throw new Error(`Keycloak ${pathname}: ${response.status}`)
    return response.json
  },
  id: async () => (await keycloak.admin('/users?exact=true&username=kc.inventar'))[0].id,
  setActive: async enabled => keycloak.admin(`/users/${await keycloak.id()}`, 'PUT', { enabled }),
  endAll: async () => keycloak.admin(`/users/${await keycloak.id()}/logout`, 'POST'),
  async signOut(page, realm = 'jf-dev') {
    await page.goto(`https://keycloak.localhost/realms/${realm}/protocol/openid-connect/logout`)
    await page.locator('#kc-logout').click()
    await page.waitForLoadState()
  },
}
const authentik = {
  // Der Versand läuft über den Worker von authentik.
  user: 'ak.inventar', wait: 60,
  async setActive(active) {
    const call = (pathname, options = {}) => request(`https://authentik.localhost/api/v3${pathname}`, {
      ...options, headers: { Authorization: 'Bearer nur-dev-api-token', 'Content-Type': 'application/json' },
    })
    const [user] = (await call('/core/users/?username=ak.inventar')).json.results
    const { status } = await call(`/core/users/${user.pk}/`, { method: 'PATCH', body: JSON.stringify({ is_active: active }) })
    if (status >= 300) throw new Error(`authentik: ${status}`)
  },
  async signOut(page) {
    await page.goto('https://authentik.localhost/flows/-/default/invalidation/')
    await page.waitForTimeout(3000)
  },
}

async function check(browser, name, idp) {
  seed(name, 'local')
  await idp.setActive(true)
  const contexts = await Promise.all([1, 2].map(() => browser.newContext({ locale: 'de-DE' })))
  const [first, second] = contexts
  try {
    const { page } = await login(first, name, idp.user)
    await login(second, name, idp.user)
    report(`${name} in zwei Browsern angemeldet`, (await signedIn(first)) && (await signedIn(second)))

    const forged = await request(`${APP}/api/v1/auth/oidc/backchannel-logout/`, form({ logout_token: 'e30.e30.e30' }))
    report(`${name} gefälschtes Token abgelehnt`, forged.status === 400 && (await signedIn(first)), `HTTP ${forged.status}`)

    await idp.signOut(page)
    const ended = await secondsUntilEnd(first, idp.wait)
    report(`${name} Abmeldung beendet diese Sitzung`, ended !== null, ended === null ? 'besteht noch' : `nach ${ended.toFixed(1)} s`)
    report(`${name} anderer Browser bleibt angemeldet`, await signedIn(second))

    await idp.setActive(false)
    let last = await secondsUntilEnd(second, idp.wait)
    if (idp.endAll) {
      report(`${name} Deaktivieren allein beendet nichts`, last === null)
      await idp.endAll()
      last = await secondsUntilEnd(second, idp.wait)
    }
    report(`${name} ${idp.endAll ? 'alle Sitzungen abgemeldet' : 'Konto deaktiviert'}`, last !== null, last === null ? 'besteht noch' : `nach ${last.toFixed(1)} s`)
  } catch (error) {
    report(name, false, error.message.split('\n')[0])
  } finally {
    await idp.setActive(true)
    await Promise.all(contexts.map(context => context.close()))
  }
}

async function main() {
  const browser = await launchChrome()
  for (const [name, idp] of Object.entries({ keycloak, authentik })) {
    if (!process.env.JF_SSO_IDP || process.env.JF_SSO_IDP === name) await check(browser, name, idp)
  }
  await browser.close()
  result()
}
module.exports = { authentik, keycloak, secondsUntilEnd }
if (require.main === module) main().catch(error => { console.error(error); process.exit(1) })
