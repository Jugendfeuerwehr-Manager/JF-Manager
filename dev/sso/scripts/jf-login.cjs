#!/usr/bin/env node
/* Nur Entwicklung: SSO-Anmeldung an JF-Manager gegen echte Identity Provider.
 *
 * Hält den heutigen Stand fest (Ausgangspunkt vor Phase 1). Ändert Phase 1 das
 * Verhalten, wird hier die Erwartung angepasst. Aufruf: make sso-test.
 */
const { execFileSync } = require('node:child_process')
const { ROOT, answerPrompts, launchChrome } = require('./lib.cjs')
const fs = require('node:fs')
const path = require('node:path')

const APP = 'https://jf.localhost'
function seed(provider, trust) {
  const out = execFileSync('docker', ['compose', '--profile', 'app', 'exec', '-T', '-e', `JF_SSO_PROVIDER=${provider}`, '-e', `JF_SSO_TRUST_MFA=${trust ? 1 : 0}`,
    'jf-backend', 'python', 'manage.py', 'shell', '-c', fs.readFileSync(path.join(__dirname, 'seed_jf.py'), 'utf8')], { cwd: ROOT, encoding: 'utf8' })
  if (!out.includes('JF_SEED_OK')) throw new Error(out)
}

async function login(browser, provider, user) {
  const context = await browser.newContext()
  try {
    const page = await context.newPage()
    await page.goto(`${APP}/login`)
    await page.getByRole('button', { name: new RegExp(`Mit ${provider} anmelden`, 'i') }).click()
    await page.waitForURL(url => url.origin !== APP)
    const asked = await answerPrompts(page, user, url => new URL(url).origin === APP)
    await page.waitForURL(url => url.origin === APP && url.pathname !== '/auth/oidc/callback')
    const session = await page.evaluate(async () => (await fetch('/api/v1/auth/session/')).json())
    return { asked, session, path: new URL(page.url()).pathname }
  } finally { await context.close() }
}

const describe = ({ session }) => !session.authenticated ? 'nicht angemeldet' : session.mfa_setup_required ? 'gesperrt bis MFA' : 'angemeldet'
// [Konto, Faktor gefragt?, Ergebnis je trust_provider_mfa]
const EXPECTED = {
  keycloak: [
    ['kc.inventar', false, { 0: 'angemeldet', 1: 'angemeldet' }],
    ['kc.betreuer', false, { 0: 'gesperrt bis MFA', 1: 'gesperrt bis MFA' }],
    // JF-Manager fragt heute keine Stufe an, Keycloak verlangt deshalb nur das Passwort.
    ['kc.jugendwart', false, { 0: 'gesperrt bis MFA', 1: 'gesperrt bis MFA' }],
    ['kc.admin', false, { 0: 'gesperrt bis MFA', 1: 'gesperrt bis MFA' }],
  ],
  authentik: [
    ['ak.inventar', false, { 0: 'angemeldet', 1: 'angemeldet' }],
    ['ak.betreuer', false, { 0: 'gesperrt bis MFA', 1: 'gesperrt bis MFA' }],
    ['ak.jugendwart', true, { 0: 'gesperrt bis MFA', 1: 'angemeldet' }],
    ['ak.admin', true, { 0: 'gesperrt bis MFA', 1: 'angemeldet' }],
  ],
}

async function main() {
  const browser = await launchChrome()
  let failed = 0
  // Nacheinander je Einstellung (eine OIDC-Konfiguration), die Konten parallel.
  for (const provider of Object.keys(EXPECTED)) for (const trust of [0, 1]) {
    seed(provider, trust)
    await Promise.all(EXPECTED[provider].map(async ([user, otp, results]) => {
      let line
      try {
        const result = await login(browser, provider, user)
        const ok = describe(result) === results[trust] && result.asked.includes('code') === otp
        if (!ok) failed++
        line = `${ok ? 'ok    ' : 'FEHLER'} ${describe(result)} (erwartet: ${results[trust]}), gefragt: ${result.asked.join('+')}, Seite ${result.path}`
      } catch (error) { failed++; line = `FEHLER ${error.message.split('\n')[0]}` }
      console.log(`${provider} trust_provider_mfa=${trust} ${user}: ${line}`)
    }))
  }
  await browser.close()
  console.log(failed ? `${failed} Abweichungen` : 'alle Anmeldungen wie erwartet')
  process.exit(failed ? 1 : 0)
}
main().catch(error => { console.error(error); process.exit(1) })
