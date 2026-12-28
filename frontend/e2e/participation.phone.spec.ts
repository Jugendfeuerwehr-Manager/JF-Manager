import { expect, test } from '@playwright/test'
import { sessionFile } from './demo'
import { openParticipation, viewSwitch } from './participation'

test.describe('Teilnahme am Handy', () => {
  test.use({ storageState: async ({}, use) => { await use(sessionFile('admin')) } })

  test('switches between plan and participants, "back" leaves the exercise', async ({ page }) => {
    await openParticipation(page, 'Stationsausbildung')
    await viewSwitch(page).getByRole('button', { name: 'Ablauf' }).click()
    await expect(page).toHaveURL(/\/mobile$/)
    await expect(page.getByText('Begrüßung und Sicherheitseinweisung')).toBeVisible()
    await viewSwitch(page).getByRole('button', { name: /^Teilnahme/ }).click()
    await expect(page).toHaveURL(/\/participation$/)
    // Nothing may stick out sideways.
    expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0)
    await page.goBack()
    await expect(page).toHaveURL(/\/training$/)
  })

  test('records a refusal, adds the reason and corrects it', async ({ page }) => {
    await openParticipation(page, 'Stationsausbildung')
    const refuse = page.getByRole('button', { name: /: Abmelden$/ }).first()
    const name = (await refuse.getAttribute('aria-label'))!.replace(': Abmelden', '')
    await refuse.click()
    await expect(page.getByText(`${name}: Abgemeldet`)).toBeVisible()
    await page.getByRole('button', { name: 'Grund angeben' }).click()
    await page.getByRole('button', { name: 'Urlaub', exact: true }).click()
    await expect(page.getByText(`${name}: Grund gespeichert`)).toBeVisible()
    const row = page.locator('[data-answer]').filter({ hasText: name })
    await expect(row).toContainText('Urlaub')
    await row.getByRole('button', { name: 'Zusagen' }).click()
    await expect(page.getByText(`${name}: Angemeldet`)).toBeVisible()
    // The earlier refusal comes back with its reason.
    await page.getByRole('button', { name: 'Rückgängig' }).click()
    await expect(row).toContainText('Urlaub')
  })

  test('fills a position and keeps the draft without a save button', async ({ page }) => {
    await openParticipation(page, 'Aufbau Zeltlager')
    await page.getByRole('button', { name: /^Platz besetzen/ }).first().click()
    const picker = page.getByRole('dialog')
    const saved = page.waitForResponse(response => response.url().endsWith('/assignment/') && response.request().method() === 'PUT')
    const candidate = picker.locator('li button').first()
    const name = (await candidate.locator('strong').textContent())!
    await candidate.click()
    await expect(picker).toBeHidden()
    expect((await saved).ok()).toBe(true)
    await page.reload()
    await expect(page.getByRole('button', { name: `${name} zurück zu den Bewerbungen` })).toBeVisible()
    await expect(page.getByText('Entwurf gespeichert, weicht von der Veröffentlichung ab')).toBeVisible()
  })

  test('asks before leaving changed settings', async ({ page }) => {
    await openParticipation(page, 'Brandsicherheitswache')
    await page.getByRole('link', { name: /Einstellungen$/ }).click()
    await page.getByRole('button', { name: /^Portal und Hinweis/ }).click()
    await page.getByLabel(/^Kurzer Klartext/).fill('Treffpunkt am Gerätehaus')
    await page.getByRole('link', { name: 'Teilnahme' }).click()
    await page.getByRole('button', { name: 'Weiter bearbeiten' }).click()
    await expect(page.getByLabel(/^Kurzer Klartext/)).toHaveValue('Treffpunkt am Gerätehaus')
    await page.getByRole('button', { name: 'Speichern' }).click()
    await expect(page).toHaveURL(/\/participation$/)
    await page.goBack()
    await expect(page).toHaveURL(/\/training$/)
  })
})
