#!/usr/bin/env node
/* Nur Entwicklung: misst, was Keycloak und authentik wirklich liefern.
 *
 * Spielt die Anwendung (Authorization Code + PKCE, Signaturprüfung, Empfang des
 * Back-Channel-Logouts) und bedient die Anmeldeseiten in Chrome. Je Szenario ein
 * eigenes Wegwerf-Konto "probe-…". Ergebnis: dev/sso/claims-matrix.md.
 * Aufruf: make sso-probe (dev/sso/README.md).
 */
const crypto = require('node:crypto')
const fs = require('node:fs')
const http = require('node:http')
const path = require('node:path')
const { execFileSync } = require('node:child_process')
const { ROOT, PASSWORD, OTP_SECRET, sleep, request, form, answerPrompts, launchChrome } = require('./lib.cjs')

const CLIENT_SECRET = 'nur-dev-client-secret'
const REDIRECT = 'https://probe.localhost/callback'
// Kleiner positiver Wert: authentik wertet 0 nur einmal je Sitzung aus (Szenario 13).
const STEP_UP_MAX_AGE = 10
const LOGOUT_EVENT = 'http://schemas.openid.net/event/backchannel-logout'
const b64 = value => Buffer.from(value).toString('base64url')

// ---- Empfänger für Rücksprung und Back-Channel-Logout (Caddy leitet hierher weiter).
const logouts = []
const PAGE = `<!doctype html><title>probe</title><script>
if (location.pathname === '/callback') {
  const channel = new BroadcastChannel('probe')
  channel.postMessage({ state: new URLSearchParams(location.search).get('state'), opener: !!window.opener })
}</script>ok`
const server = http.createServer((req, res) => {
  if (req.method === 'POST' && req.url === '/backchannel-logout') {
    let body = ''
    req.on('data', chunk => (body += chunk))
    req.on('end', () => {
      logouts.push({ at: Date.now(), token: new URLSearchParams(body).get('logout_token') || '' })
      res.writeHead(200, { 'Cache-Control': 'no-store' }).end()
    })
    return
  }
  res.writeHead(200, { 'Content-Type': 'text/html' }).end(PAGE)
})

async function verify(jwt, discovery, audience) {
  const [head, payload, signature] = jwt.split('.')
  const header = JSON.parse(Buffer.from(head, 'base64url'))
  const claims = JSON.parse(Buffer.from(payload, 'base64url'))
  if (!['RS256', 'ES256'].includes(header.alg)) throw new Error(`alg ${header.alg}`)
  const { keys } = (await request(discovery.jwks_uri)).json
  const key = crypto.createPublicKey({ key: keys.find(k => k.kid === header.kid), format: 'jwk' })
  const options = header.alg === 'ES256' ? { key, dsaEncoding: 'ieee-p1363' } : key
  if (!crypto.verify('sha256', Buffer.from(`${head}.${payload}`), options, Buffer.from(signature, 'base64url')))
    throw new Error('Signatur ungültig')
  if (claims.iss !== discovery.issuer) throw new Error(`iss ${claims.iss}`)
  if (![].concat(claims.aud).includes(audience)) throw new Error(`aud ${claims.aud}`)
  return claims
}

class Session {
  constructor(idp, context, user) { Object.assign(this, { idp, context, user }) }

  async start(client, params) {
    const flow = { client, verifier: b64(crypto.randomBytes(48)), state: b64(crypto.randomBytes(16)), nonce: b64(crypto.randomBytes(16)) }
    flow.discovery = this.idp.discovery[client]
    const { par, ...rest } = params
    const query = {
      response_type: 'code', client_id: client, redirect_uri: REDIRECT, scope: 'openid email profile',
      state: flow.state, nonce: flow.nonce, code_challenge_method: 'S256',
      code_challenge: crypto.createHash('sha256').update(flow.verifier).digest('base64url'), ...rest,
    }
    let visible = query
    if (par) {
      // PAR (RFC 9126): Die Parameter gehen direkt an den IdP, der Browser sieht nur einen Verweis.
      const pushed = await request(flow.discovery.pushed_authorization_request_endpoint, form({ ...query, client_secret: CLIENT_SECRET }))
      if (pushed.status !== 201) throw new Error(`PAR ${pushed.status} ${pushed.text}`)
      visible = { client_id: client, request_uri: pushed.json.request_uri }
    }
    flow.url = `${flow.discovery.authorization_endpoint}?${new URLSearchParams(visible)}`
    return flow
  }

  async finish(flow, url, asked) {
    const query = new URL(url).searchParams
    if (query.get('state') !== flow.state) throw new Error('state')
    if (query.get('error')) return { asked, error: query.get('error') }
    const response = await request(flow.discovery.token_endpoint, form({
      grant_type: 'authorization_code', code: query.get('code'), redirect_uri: REDIRECT,
      client_id: flow.client, client_secret: CLIENT_SECRET, code_verifier: flow.verifier,
    }))
    if (!response.json?.id_token) throw new Error(`Token-Endpunkt ${response.status} ${response.text.slice(0, 200)}`)
    const claims = await verify(response.json.id_token, flow.discovery, flow.client)
    if (claims.nonce !== flow.nonce) throw new Error('nonce')
    const freshAuth = claims.auth_time > (this.lastAuthTime || 0)
    this.lastAuthTime = claims.auth_time
    return { asked, claims, idToken: response.json.id_token, freshAuth }
  }

  async login(client, params = {}) {
    // Abstand, damit ein neues auth_time (volle Sekunden) sicher vom alten zu unterscheiden ist.
    const gap = Number(params.max_age || 0) + 3
    if (this.lastAuthTime) await sleep(Math.max(0, (this.lastAuthTime + gap) * 1000 - Date.now()))
    const flow = await this.start(client, params)
    const page = await this.context.newPage()
    try {
      await page.goto(flow.url, { waitUntil: 'commit' })
      const asked = await answerPrompts(page, this.user, url => url.startsWith(REDIRECT))
      if (asked.includes('FAKTOR EINRICHTEN')) return { note: `${asked.join(' + ')} (Anmeldung geht erst danach weiter)` }
      return await this.finish(flow, page.url(), asked)
    } finally { await page.close() }
  }

  // Wie im geplanten Step-up: Popup, Rückmeldung nur über BroadcastChannel.
  async popup(client, params) {
    const flow = await this.start(client, params)
    const main = await this.context.newPage()
    const coop = new Set()
    this.context.on('response', response => {
      const value = response.headers()['cross-origin-opener-policy']
      if (value && !response.url().startsWith('https://probe.')) coop.add(value)
    })
    await main.goto('https://probe.localhost/')
    await main.evaluate(() => {
      window.received = new Promise(resolve => { new BroadcastChannel('probe').onmessage = event => resolve(event.data) })
    })
    const opened = this.context.waitForEvent('page')
    await main.evaluate(url => { window.open(url, 'stepup', 'width=500,height=700') }, flow.url)
    const page = await opened
    const asked = await answerPrompts(page, this.user, url => url.startsWith(REDIRECT))
    const message = await main.evaluate(() => Promise.race([window.received, new Promise(r => setTimeout(() => r(null), 5000))]))
    const result = await this.finish(flow, page.url(), asked)
    return { ...result, extra: `COOP: ${[...coop].join(', ') || 'keiner'}; BroadcastChannel: ${message?.state === flow.state ? 'kommt an' : 'KOMMT NICHT AN'}; window.opener: ${message?.opener ? 'vorhanden' : 'fehlt'}` }
  }
}

async function waitForLogout(session, claims, since, client) {
  const seconds = session.idp.logoutWait
  for (let i = 0; i < seconds * 5; i++) {
    for (const entry of logouts.filter(item => item.at >= since)) {
      const token = await verify(entry.token, session.idp.discovery[client], client).catch(() => null)
      if (!token || (token.sid !== claims.sid && token.sub !== claims.sub)) continue
      return `POST nach ${((entry.at - since) / 1000).toFixed(1)} s; sid ${token.sid === claims.sid ? 'passt' : token.sid ? 'WEICHT AB' : 'fehlt'}; sub ${token.sub === claims.sub ? 'passt' : token.sub ? 'WEICHT AB' : 'fehlt'}; events ${token.events?.[LOGOUT_EVENT] ? 'ok' : 'FEHLT'}; nonce ${token.nonce ? 'VORHANDEN' : 'fehlt (richtig)'}`
    }
    await sleep(200)
  }
  return `KEIN POST innerhalb von ${seconds} s`
}

// ---- Identity Provider
const keycloak = {
  name: 'Keycloak', logoutWait: 10, clients: ['jf-probe', 'jf-probe-kurz'],
  issuer: () => 'https://keycloak.localhost/realms/jf-dev',
  async admin(pathname, options = {}) {
    const token = (await request('https://keycloak.localhost/realms/master/protocol/openid-connect/token', form({
      grant_type: 'password', client_id: 'admin-cli', username: 'admin', password: 'nur-dev-admin',
    }))).json.access_token
    return request(`https://keycloak.localhost/admin/realms/jf-dev${pathname}`, {
      ...options, headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
      body: options.body && JSON.stringify(options.body),
    })
  },
  async createUsers(users) {
    await Promise.all(users.map(async ({ username, otp }) => {
      for (const old of (await this.admin(`/users?exact=true&username=${username}`)).json) await this.admin(`/users/${old.id}`, { method: 'DELETE' })
      const credentials = [{ type: 'password', value: PASSWORD }]
      if (otp) credentials.push({ type: 'otp', secretData: JSON.stringify({ value: OTP_SECRET }), credentialData: JSON.stringify({ subType: 'totp', digits: 6, counter: 0, period: 30, algorithm: 'HmacSHA1' }) })
      const made = await this.admin('/users', { method: 'POST', body: { username, enabled: true, email: `${username}@example.org`, emailVerified: true, firstName: 'Test', lastName: username, groups: ['/jf-wache1'], credentials } })
      if (made.status !== 201) throw new Error(`Keycloak-Konto ${username}: ${made.status} ${made.text}`)
    }))
  },
  async disable(username) {
    const [user] = (await this.admin(`/users?exact=true&username=${username}`)).json
    const body = { ...(await this.admin(`/users/${user.id}`)).json, enabled: false }
    return this.admin(`/users/${user.id}`, { method: 'PUT', body })
  },
  async endSessions(username) {
    const [user] = (await this.admin(`/users?exact=true&username=${username}`)).json
    return this.admin(`/users/${user.id}/logout`, { method: 'POST' })
  },
  async logout(session, result) {
    const page = await session.context.newPage()
    await page.goto(`${this.discovery['jf-probe'].end_session_endpoint}?${new URLSearchParams({ id_token_hint: result.idToken })}`)
    await page.close()
  },
}
const authentik = {
  // Der Versand läuft über den authentik-Worker und dauert unter Last deutlich länger.
  name: 'authentik', logoutWait: 45, clients: ['jf-probe', 'jf-probe-merken'],
  issuer: client => `https://authentik.localhost/application/o/${client}`,
  api: (pathname, options = {}) => request(`https://authentik.localhost/api/v3${pathname}`, {
    ...options, headers: { Authorization: 'Bearer nur-dev-api-token', 'Content-Type': 'application/json' }, body: options.body && JSON.stringify(options.body),
  }),
  async createUsers(users) {
    const list = users.map(user => ({ ...user, groups: ['jf-wache1'] }))
    const out = execFileSync('docker', ['compose', 'exec', '-T', '-e', `JF_PASSWORD=${PASSWORD}`, '-e', `JF_OTP=${OTP_SECRET}`, '-e', `JF_USERS=${JSON.stringify(list)}`,
      'authentik-worker', 'ak', 'shell', '-c', fs.readFileSync(path.join(__dirname, 'authentik_users.py'), 'utf8')], { cwd: ROOT, encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] })
    if (!out.includes('JF_USERS_OK')) throw new Error('authentik-Testkonten fehlen')
  },
  async disable(username) {
    const user = (await this.api(`/core/users/?username=${username}`)).json.results[0]
    return this.api(`/core/users/${user.pk}/`, { method: 'PATCH', body: { is_active: false } })
  },
  async logout(session) {
    const page = await session.context.newPage()
    await page.goto('https://authentik.localhost/flows/-/default/invalidation/')
    await page.waitForTimeout(3000)
    await page.close()
  },
}

// ---- Szenarien: [Nummer, Titel, OTP eingerichtet, async (session) => Zeilen [Schritt, Ergebnis]]
const essential = value => JSON.stringify({ id_token: { acr: { essential: true, values: [value] } } })
function scenarios(idp) {
  const kc = idp === keycloak
  const remember = kc ? 'jf-probe' : 'jf-probe-merken' // zweiter Faktor wird 10 Tage gemerkt
  const level2 = kc ? { acr_values: 'aal2' } : {}
  // So wie JF-Manager das Step-up anfordern soll.
  const stepUp = { max_age: String(STEP_UP_MAX_AGE), ...(kc ? { claims: essential('aal2') } : {}) }
  const list = [
    ['1', 'Nur Passwort, kein Faktor eingerichtet', false, async s => [['ohne Vorgabe', await s.login('jf-probe')]]],
    ['2–3', 'Zweiter Faktor, danach stille Wiederanmeldung', true, async s => [
      [kc ? '`acr_values=aal2`' : 'ohne Vorgabe', await s.login(remember, level2)],
      ['gleiche Anfrage noch einmal', await s.login(remember, level2)]]],
    ['4/10', 'Faktor ist gemerkt, dann `max_age=0`', true, async s => [
      ['erste Anmeldung', await s.login(remember, level2)],
      ['`max_age=0`', await s.login(remember, { ...level2, max_age: '0' })]]],
    ['5/10', 'Faktor ist gemerkt, dann `prompt=login`', true, async s => [
      ['erste Anmeldung', await s.login(remember, level2)],
      ['`prompt=login`', await s.login(remember, { ...level2, prompt: 'login' })]]],
    ['8', 'Abmeldung beim IdP', true, async s => {
      const result = await s.login('jf-probe', level2)
      const since = Date.now()
      await idp.logout(s, result)
      return [['Abmeldung', { note: await waitForLogout(s, result.claims, since, 'jf-probe') }]]
    }],
    ['9', 'Konto beim IdP deaktiviert', true, async s => {
      const result = await s.login('jf-probe', level2)
      const since = Date.now()
      const response = await idp.disable(s.user)
      if (response.status >= 300) throw new Error(`Deaktivieren ${response.status}`)
      const rows = [['Deaktivierung per API', { note: await waitForLogout(s, result.claims, since, 'jf-probe') }]]
      if (idp.endSessions) {
        const again = Date.now()
        await idp.endSessions(s.user)
        rows.push(['zusätzlich „alle Sitzungen abmelden“', { note: await waitForLogout(s, result.claims, again, 'jf-probe') }])
      }
      return rows
    }],
    [
      '11', `Step-up mit \`max_age=${STEP_UP_MAX_AGE}\` zweimal hintereinander, Faktor ist gemerkt`, true, async s => [
      ['erste Anmeldung', await s.login(remember, level2)],
      ['Step-up 1', await s.login(remember, stepUp)],
      ['Step-up 2', await s.login(remember, stepUp)]]],
    ['12', 'Step-up im Popup (Chrome)', true, async s => [['Popup', await s.popup('jf-probe', stepUp)]]],
  ]
  if (kc) list.push(
    ['6–7', 'Von Stufe 1 auf Stufe 2', true, async s => [
      ['ohne Vorgabe', await s.login('jf-probe')],
      ['`acr_values=aal2`', await s.login('jf-probe', level2)]]],
    ['7b', 'Stufe 2 verlangt, kein Faktor eingerichtet', false, async s => [
      ['`acr` essential `aal2`', await s.login('jf-probe', { claims: essential('aal2') })]]],
    ['7c', 'Unbekannte Stufe', true, async s => [
      ['`acr_values=gibtsnicht`', await s.login('jf-probe', { acr_values: 'gibtsnicht' })]]],
    ['13', 'Manipulation: Passwortstufe abgelaufen, Faktor gemerkt, `max_age` aus der URL entfernt', true, async s => [
      ['erste Anmeldung', await s.login('jf-probe-kurz', level2)],
      ['Step-up ohne `max_age`', await s.login('jf-probe-kurz', { claims: essential('aal2') })],
      ['Step-up mit `max_age`', await s.login('jf-probe-kurz', stepUp)]]],
    ['14', 'Step-up mit PAR (Parameter nicht im Browser)', true, async s => [
      ['erste Anmeldung', await s.login('jf-probe', level2)],
      ['Step-up per PAR', await s.login('jf-probe', { ...stepUp, par: true })]]])
  else list.push(
    ['13', 'Faktor immer abgefragt (threshold 0), `prompt=login` mehrfach', true, async s => [
      ['erste Anmeldung', await s.login('jf-probe')],
      ['`prompt=login` 1', await s.login('jf-probe', { prompt: 'login' })],
      ['`prompt=login` 2', await s.login('jf-probe', { prompt: 'login' })]]],
    ['14', `Faktor immer abgefragt (threshold 0), Step-up mit \`max_age=${STEP_UP_MAX_AGE}\``, true, async s => [
      ['erste Anmeldung', await s.login('jf-probe')],
      ['stille Wiederanmeldung', await s.login('jf-probe')],
      ['Step-up 1', await s.login('jf-probe', stepUp)],
      ['Step-up 2', await s.login('jf-probe', stepUp)]]])
  return list
}

const cell = value => String(value).replace(/[\\|]/g, '\\$&')
function row(number, step, r) {
  if (r.note) return `| ${number} | ${cell(step)} | ${cell(r.note)} | | | | |`
  if (r.error) return `| ${number} | ${cell(step)} | ${r.asked.join(' + ') || '–'} | Fehler \`${r.error}\` | | | |`
  const c = r.claims
  return `| ${number} | ${cell(step)} | ${r.asked.join(' + ') || '**nichts**'} | \`${c.acr ?? 'fehlt'}\` | ${c.amr ? `\`${JSON.stringify(c.amr)}\`` : 'fehlt'} | ${c.auth_time ? (r.freshAuth ? 'neu' : '**unverändert**') : 'fehlt'} | ${r.extra || `sid ${c.sid ? 'ja' : 'nein'}, email_verified ${c.email_verified}, groups ${JSON.stringify(c.groups)}`} |`
}

async function main() {
  const started = Date.now()
  await new Promise((resolve, reject) => server.on('error', reject).listen(8499, process.env.PROBE_BIND || '127.0.0.1', resolve))
  const browser = await launchChrome()
  const only = process.env.PROBE_ONLY?.split(',')
  let failed = 0
  const idps = [keycloak, authentik].filter(idp => !process.env.PROBE_IDP || idp.name.toLowerCase() === process.env.PROBE_IDP)
  const sections = await Promise.all(idps.map(async idp => {
    idp.discovery = {}
    for (const client of idp.clients) idp.discovery[client] = (await request(`${idp.issuer(client).replace(/\/$/, '')}/.well-known/openid-configuration`)).json
    const list = scenarios(idp).filter(([number]) => !only || only.includes(number))
    const username = number => `probe-${number.replace(/[^0-9a-z]/g, '-')}`
    await idp.createUsers(list.map(([number, , otp]) => ({ username: username(number), otp })))
    const results = new Array(list.length)
    const queue = list.map((item, index) => [index, item])
    const worker = async () => {
      for (let next; (next = queue.shift());) {
        const [index, [number, title, , run]] = next
        const context = await browser.newContext()
        try {
          const rows = await run(new Session(idp, context, username(number)))
          results[index] = rows.map(([step, result]) => row(number, `${title}: ${step}`, result))
        } catch (error) {
          failed++
          results[index] = [`| ${number} | ${title} | MESSFEHLER: ${cell(error.message.split('\n')[0])} | | | | |`]
        } finally { await context.close() }
      }
    }
    await Promise.all(Array.from({ length: 7 }, worker))
    const d = idp.discovery['jf-probe']
    const fields = ['acr_values_supported', 'claims_parameter_supported', 'backchannel_logout_supported', 'backchannel_logout_session_supported', 'code_challenge_methods_supported', 'pushed_authorization_request_endpoint']
    return [`## ${idp.name}`, '', '| Nr. | Schritt | Abgefragt / Ergebnis | `acr` | `amr` | `auth_time` | Weiteres |', '| --- | --- | --- | --- | --- | --- | --- |', ...results.flat(), '',
      'Discovery:', '', ...fields.map(name => `- \`${name}\`: \`${JSON.stringify(d[name]) ?? 'fehlt'}\``), ''].join('\n')
  }))
  await browser.close()
  server.close()
  const images = [...fs.readFileSync(path.join(ROOT, 'compose.yml'), 'utf8').matchAll(/image: (\S*(?:keycloak|goauthentik)\S*?)@/g)].map(match => `\`${match[1]}\``)
  const text = `# Claims-Matrix (gemessen)\n\nErzeugt von \`make sso-probe\` am ${new Date().toISOString().slice(0, 10)}, nicht von Hand ändern. Images: ${images.join(', ')}.\nAuswertung: \`docs/architecture/sso-assurance.md\`, Abschnitt 4.3.\n\n${sections.join('\n')}`
  if (!only && !failed && idps.length === 2) fs.writeFileSync(path.join(ROOT, 'claims-matrix.md'), text)
  console.log(text)
  console.log(`${((Date.now() - started) / 1000).toFixed(0)} s, Messfehler: ${failed}`)
  process.exit(failed ? 1 : 0)
}
main().catch(error => { console.error(error); process.exit(1) })
