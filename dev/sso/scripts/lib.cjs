/* Nur Entwicklung: gemeinsame Teile von claims-probe.cjs und jf-login.cjs. */
const crypto = require('node:crypto')
const fs = require('node:fs')
const https = require('node:https')
const path = require('node:path')
const tls = require('node:tls')

const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core')

const ROOT = path.join(__dirname, '..')
const CA = fs.readFileSync(path.join(ROOT, '.ca/root.crt'))
const PASSWORD = 'nur-dev-passwort'
const OTP_SECRET = 'JFDEVOTPSECRET012345'
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms))

// *.localhost liegt immer auf diesem Rechner; das Zertifikat wird gegen die Dev-CA geprüft.
const lookup = (_host, options, done) =>
  options.all ? done(null, [{ address: '127.0.0.1', family: 4 }]) : done(null, '127.0.0.1', 4)

function request(url, { method = 'GET', headers = {}, body } = {}) {
  return new Promise((resolve, reject) => {
    const req = https.request(url, { method, headers, ca: CA, lookup }, res => {
      let text = ''
      res.on('data', chunk => (text += chunk))
      res.on('end', () => {
        let json = null
        try { json = JSON.parse(text) } catch { /* kein JSON */ }
        resolve({ status: res.statusCode, text, json })
      })
    })
    req.on('error', reject)
    req.end(body)
  })
}
const form = values => ({
  method: 'POST',
  headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
  body: new URLSearchParams(values).toString(),
})

// ---- TOTP: jeder Code gilt nur einmal, daher je Konto ein Zeitfenster weiter.
const lastStep = new Map()
async function otpCode(user) {
  const step = Math.max(Math.floor(Date.now() / 30000), (lastStep.get(user) || 0) + 1)
  lastStep.set(user, step)
  // Beide IdPs nehmen den Code des nächsten Fensters schon an.
  const wait = (step - 1) * 30000 + 500 - Date.now()
  if (wait > 0) await sleep(wait)
  const counter = Buffer.alloc(8)
  counter.writeBigUInt64BE(BigInt(step))
  const digest = crypto.createHmac('sha1', OTP_SECRET).update(counter).digest()
  const value = digest.readUInt32BE(digest[19] & 15) & 0x7fffffff
  return String(value % 1000000).padStart(6, '0')
}

// ---- Anmeldeseite bedienen und festhalten, wonach gefragt wurde.
// `done(url)` meldet, dass der Browser zurück in der Anwendung ist.
async function answerPrompts(page, user, done) {
  const asked = []
  const deadline = Date.now() + 75000
  while (Date.now() < deadline) {
    if (page.isClosed() || done(page.url())) return asked
    const fields = {
      // authentik legt auf jeder Seite Zusatzfelder für Passwortmanager an; es zählt nur die Stage.
      benutzer: page.locator('input#username:visible, ak-stage-identification input[name="uidField"]:visible').first(),
      passwort: page.locator('input#password:visible, ak-stage-password input[name="password"]:visible').first(),
      code: page.locator('input#otp:visible, ak-stage-authenticator-validate input[name="code"]:visible').first(),
    }
    // Kein zweiter Faktor vorhanden: Keycloak bietet dessen Einrichtung an.
    if (await page.locator('input#totp:visible').count().catch(() => 0)) return [...asked, 'FAKTOR EINRICHTEN']
    const shown = []
    for (const [name, locator] of Object.entries(fields)) if (await locator.count().catch(() => 0)) shown.push(name)
    if (!shown.length) { await sleep(150); continue }
    try {
      const last = shown[shown.length - 1]
      for (const name of shown) {
        const value = name === 'benutzer' ? user : name === 'passwort' ? PASSWORD : await otpCode(user)
        await fields[name].fill(value, { timeout: 3000 })
      }
      const before = page.url()
      await fields[last].press('Enter', { timeout: 3000 })
      asked.push(...shown)
      if (asked.filter(name => name === last).length > 3) throw new Error(`REJECTED ${last} wird immer wieder verlangt: ${asked.join('+')}`)
      // Auf die nächste Seite warten, damit kein Feld doppelt beantwortet wird.
      for (let i = 0; i < 80; i++) {
        await sleep(100)
        if (page.isClosed() || page.url() !== before || !(await fields[last].count().catch(() => 0))) break
      }
    } catch (error) {
      if (error.message.startsWith('REJECTED')) throw error
      await sleep(200) // Seite wechselte gerade; neu ansehen.
    }
  }
  throw new Error(`Zeitlimit; zuletzt ${new URL(page.url()).pathname}, gefragt: ${asked.join('+') || '–'}`)
}

// Chrome vertraut nur dem Zwischenzertifikat, das zuvor gegen die Dev-CA geprüft wurde.
function trustedKey() {
  return new Promise((resolve, reject) => {
    const socket = tls.connect({ host: '127.0.0.1', port: 443, servername: 'probe.localhost', ca: CA }, () => {
      const issuer = new crypto.X509Certificate(socket.getPeerCertificate(true).issuerCertificate.raw)
      socket.end()
      resolve(crypto.createHash('sha256').update(issuer.publicKey.export({ type: 'spki', format: 'der' })).digest('base64'))
    })
    socket.on('error', reject)
  })
}

async function launchChrome() {
  return chromium.launch({
    executablePath: process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    headless: process.env.HEADED !== '1',
    args: [`--ignore-certificate-errors-spki-list=${await trustedKey()}`],
  })
}

module.exports = { ROOT, PASSWORD, OTP_SECRET, sleep, request, form, answerPrompts, launchChrome, otpCode }
