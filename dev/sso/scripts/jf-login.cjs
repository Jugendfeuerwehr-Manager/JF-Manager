#!/usr/bin/env node
/* Nur Entwicklung: Anmeldung und Bestätigung in JF-Manager gegen echte Identity Provider.
 *
 * Je IdP werden zwei Einstellungen geprüft: JF-Manager prüft den zweiten Faktor
 * selbst ("local"), oder der IdP übernimmt ihn ("provider"). Danach folgen
 * Bestätigung, Wiederholung und Manipulation. Aufruf: make sso-test.
 * JF_SSO_IDP=keycloak|authentik beschränkt auf einen IdP.
 */
const { execFileSync } = require('node:child_process')
const { ROOT, answerPrompts, launchChrome } = require('./lib.cjs')
const fs = require('node:fs')
const path = require('node:path')

const APP = 'https://jf.localhost'
const SHOTS = process.env.JF_SSO_SHOTS // Ordner für Bildschirmfotos, sonst keine
let failed = 0
function report(name, ok, detail = '') {
  if (!ok) failed++
  console.log(`${ok ? 'ok    ' : 'FEHLER'} ${name}${detail ? `: ${detail}` : ''}`)
}

function result() {
  console.log(failed ? `${failed} Abweichungen` : 'alles wie erwartet')
  process.exit(failed ? 1 : 0)
}

function django(code, env = {}) {
  const flags = Object.entries(env).flatMap(([key, value]) => ['-e', `${key}=${value}`])
  return execFileSync('docker', ['compose', '--profile', 'app', 'exec', '-T', ...flags, 'jf-backend', 'python', 'manage.py', 'shell', '-c', code], { cwd: ROOT, encoding: 'utf8' })
}
function seed(provider, mode, overrides = {}) {
  const out = django(fs.readFileSync(path.join(__dirname, 'seed_jf.py'), 'utf8'), { JF_SSO_PROVIDER: provider, JF_SSO_MODE: mode, ...overrides })
  if (!out.includes('JF_SEED_OK')) throw new Error(out)
}
/** Zeitstempel der laufenden Sitzung zurückdrehen, statt Tage zu warten. */
async function age(context, key, seconds) {
  const cookie = (await context.cookies(APP)).find(item => item.name.includes('sessionid'))
  django(`
import os
from importlib import import_module
from django.conf import settings
session = import_module(settings.SESSION_ENGINE).SessionStore(os.environ["SESSION"])
session[os.environ["STAMP"]] = session.get(os.environ["STAMP"], 0) - int(os.environ["SECONDS"])
session.save()`, { SESSION: cookie.value, STAMP: key, SECONDS: String(seconds) })
}

const inApp = url => new URL(url).origin === APP && !new URL(url).pathname.startsWith('/api/')
const session = page => page.evaluate(async () => (await fetch('/api/v1/auth/session/')).json())
const shot = async (page, name) => {
  if (!SHOTS) return
  await page.waitForTimeout(1500) // Einblendungen abwarten
  await page.screenshot({ path: path.join(SHOTS, `${name}.png`) })
}

async function login(context, provider, user) {
  const page = await context.newPage()
  await page.goto(`${APP}/login`)
  await page.getByRole('button', { name: new RegExp(`Mit ${provider} anmelden`, 'i') }).click()
  await page.waitForURL(url => url.origin !== APP)
  const asked = await answerPrompts(page, user, inApp)
  if (asked.includes('FAKTOR EINRICHTEN')) return { page, asked, outcome: 'IdP verlangt Einrichtung' }
  await page.waitForURL(url => url.origin === APP && (url.pathname !== '/auth/oidc/callback' || url.searchParams.has('error')))
  const error = new URL(page.url()).searchParams.get('error')
  const state = await session(page)
  const outcome = error || (!state.authenticated ? 'nicht angemeldet' : state.mfa_setup_required ? 'gesperrt bis MFA' : 'angemeldet')
  return { page, asked, outcome }
}

/** Abfangen statt mitlesen: Nach der Weiterleitung kennt Chrome den Inhalt nicht mehr. */
async function interceptUrl(page, rewrite) {
  const seen = { url: '' }
  await page.route('**/api/v1/auth/oidc/login/**', async route => {
    const response = await route.fetch()
    seen.url = (await response.json()).authorization_url || ''
    await route.fulfill({ response, json: { authorization_url: rewrite ? rewrite(seen.url) : seen.url } })
  }, { times: 1 })
  return seen
}

/** Im Popup bestätigen; die Anwendung wiederholt die Aktion danach selbst. */
async function confirm(page, user, rewrite) {
  const button = page.getByRole('button', { name: 'Beim Anmeldedienst bestätigen' })
  await button.waitFor({ timeout: 15000 })
  const seen = await interceptUrl(page, rewrite)
  const [popup] = await Promise.all([page.context().waitForEvent('page', { timeout: 15000 }), button.click()])
  const messages = page.getByRole('dialog').getByRole('alert')
  const asked = await answerPrompts(popup, user, inApp)
  await Promise.race([
    button.waitFor({ state: 'hidden', timeout: 15000 }).then(() => page.getByRole('dialog').waitFor({ state: 'hidden', timeout: 15000 })),
    messages.waitFor({ timeout: 15000 }),
  ])
  const error = (await messages.count()) ? (await messages.innerText()).trim() : null
  for (let i = 0; i < 30 && !popup.isClosed(); i++) await page.waitForTimeout(100)
  return { asked, url: seen.url, error, closed: popup.isClosed(), popup }
}

/** Der Browser blockiert das Popup: Bestätigung mit Seitenwechsel. */
async function confirmByRedirect(page, user) {
  await page.evaluate(() => { window.open = () => null })
  await page.getByRole('button', { name: 'Beim Anmeldedienst bestätigen' }).click()
  await page.getByRole('button', { name: 'Im selben Fenster fortfahren' }).click()
  await page.waitForURL(target => target.origin !== APP || target.pathname === '/auth/oidc/callback')
  const asked = await answerPrompts(page, user, inApp)
  await page.waitForURL(target => target.origin === APP && (target.pathname !== '/auth/oidc/callback' || target.searchParams.has('error')))
  return { asked, error: new URL(page.url()).searchParams.get('error') }
}

// [Konto, Faktor beim IdP gefragt?, Ergebnis]
const LOGINS = {
  keycloak: {
    local: [
      ['kc.inventar', false, 'angemeldet'], ['kc.betreuer', false, 'gesperrt bis MFA'],
      ['kc.jugendwart', false, 'gesperrt bis MFA'], ['kc.admin', false, 'gesperrt bis MFA'],
    ],
    // Keycloak bietet Konten ohne Faktor die Einrichtung an, sobald Stufe 2 verlangt wird.
    provider: [
      ['kc.inventar', false, 'angemeldet'], ['kc.betreuer', false, 'IdP verlangt Einrichtung'],
      ['kc.jugendwart', true, 'angemeldet'], ['kc.admin', true, 'angemeldet'],
    ],
  },
  authentik: {
    local: [
      ['ak.inventar', false, 'angemeldet'], ['ak.betreuer', false, 'gesperrt bis MFA'],
      ['ak.jugendwart', true, 'gesperrt bis MFA'], ['ak.admin', true, 'gesperrt bis MFA'],
    ],
    provider: [
      ['ak.inventar', false, 'angemeldet'], ['ak.betreuer', false, 'assurance_insufficient'],
      ['ak.jugendwart', true, 'angemeldet'], ['ak.admin', true, 'angemeldet'],
    ],
  },
}

/** Eine Anmeldung der letzten zehn Sekunden (max_age) gilt beim IdP noch als frisch. */
const outlastMaxAge = page => page.waitForTimeout(12000)

/** Zweiter Faktor in offener Sitzung abgelaufen: Dialog, IdP, zurück auf dieselbe Seite. */
async function repeatFactor(provider, context, page, user) {
  await age(context, '_mfa_verified_at', 31 * 86400)
  await outlastMaxAge(page)
  await page.goto(`${APP}/members`)
  await page.getByText('Zweiten Faktor bestätigen').waitFor({ timeout: 15000 })
  await shot(page, `${provider}-wiederholung`)
  const { asked, error, closed } = await confirm(page, user)
  const status = await page.evaluate(async () => (await fetch('/api/v1/members/')).status)
  report(`${provider} ${user} Faktor nach Ablauf wiederholt`, asked.includes('code') && !error && closed && status === 200 && new URL(page.url()).pathname === '/members',
    `gefragt: ${asked.join('+') || 'nichts'}, Daten ${status}, Seite ${new URL(page.url()).pathname}`)
}

/** Sensible Einstellung ändern: einmal im Popup, einmal mit blockiertem Popup. */
async function stepUp(provider, context, page, user) {
  for (const [way, days] of [['Popup', 10], ['Seitenwechsel', 12]]) {
    await age(context, '_reauthenticated_at', 3600)
    await outlastMaxAge(page)
    await page.goto(`${APP}/settings/security`)
    const save = async () => {
      await page.locator('#config-mfa_reverify_seconds').fill(String(days))
      await page.getByRole('button', { name: 'Speichern' }).click()
    }
    await page.locator('#config-mfa_reverify_seconds').waitFor({ timeout: 15000 })
    await save()
    await page.getByText('Aktion bestätigen').waitFor({ timeout: 15000 })
    let result
    if (way === 'Popup') {
      await shot(page, `${provider}-bestaetigung`)
      result = await confirm(page, user)
      if (provider === 'keycloak') report('keycloak Vorgaben stehen nicht in der URL (PAR)', /request_uri=/.test(result.url) && !/max_age|claims|nonce/.test(result.url))
      report(`${provider} Popup schließt sich`, result.closed)
    } else {
      result = await confirmByRedirect(page, user)
      await page.locator('#config-mfa_reverify_seconds').waitFor({ timeout: 15000 })
      await save()
    }
    // Im Popup-Fall ohne weiteren Klick: Die Anwendung hat die Anfrage selbst wiederholt.
    await page.getByText('Einstellungen gespeichert.').waitFor({ timeout: 15000 })
    await page.reload()
    await page.locator('#config-mfa_reverify_seconds').waitFor({ timeout: 15000 })
    const saved = await page.locator('#config-mfa_reverify_seconds').inputValue()
    report(`${provider} ${user} Bestätigung per ${way}`, result.asked.includes('code') && !result.error && saved === String(days),
      `gefragt: ${result.asked.join('+') || 'nichts'}, gespeichert: ${saved}`)
  }
}

/** Ohne max_age antwortet der IdP still aus der bestehenden Sitzung; das darf nichts bestätigen. */
async function tampered(provider, context, page, user) {
  await age(context, '_reauthenticated_at', 3600)
  await outlastMaxAge(page)
  await page.goto(`${APP}/settings/security`)
  await page.locator('#config-mfa_reverify_seconds').waitFor({ timeout: 15000 })
  await page.locator('#config-mfa_reverify_seconds').fill('20')
  await page.getByRole('button', { name: 'Speichern' }).click()
  const { asked, error } = await confirm(page, user, url => { const target = new URL(url); target.searchParams.delete('max_age'); return target.href })
  await shot(page, `${provider}-manipuliert`)
  const status = await session(page)
  report(`${provider} ${user} max_age entfernt`, /nötigen zweiten Faktor nicht bestätigt/.test(error) && status.authenticated, `Ergebnis ${error}, gefragt: ${asked.join('+') || 'nichts'}`)
}

async function withContext(browser, name, work) {
  const context = await browser.newContext({ locale: 'de-DE' })
  try { await work(context) } catch (error) {
    report(name, false, error.message.split('\n')[0])
    for (const page of context.pages()) await shot(page, `fehler-${name.replace(/\W+/g, '-')}`).catch(() => {})
  } finally { await context.close() }
}

async function main() {
  const browser = await launchChrome()
  const providers = Object.keys(LOGINS).filter(name => !process.env.JF_SSO_IDP || process.env.JF_SSO_IDP === name)
  // Nacheinander je Einstellung (es gibt eine OIDC-Konfiguration), die Konten parallel.
  for (const provider of providers) for (const mode of ['local', 'provider']) {
    seed(provider, mode)
    await Promise.all(LOGINS[provider][mode].map(([user, otp, expected]) => withContext(browser, `${provider} ${mode} ${user}`, async context => {
      const { page, asked, outcome } = await login(context, provider, user)
      report(`${provider} ${mode} ${user}`, outcome === expected && asked.includes('code') === otp, `${outcome} (erwartet: ${expected}), gefragt: ${asked.join('+')}`)
      if (mode !== 'provider' || outcome !== 'angemeldet') return
      if (user.endsWith('.jugendwart')) await repeatFactor(provider, context, page, user)
      if (!user.endsWith('.admin')) return
      await stepUp(provider, context, page, user)
      if (provider === 'authentik') await tampered(provider, context, page, user)
    })))
  }
  await browser.close()
  result()
}
module.exports = { APP, age, confirm, django, login, outlastMaxAge, report, result, seed, session }
if (require.main === module) main().catch(error => { console.error(error); process.exit(1) })
