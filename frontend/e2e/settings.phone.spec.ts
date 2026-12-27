import { expect, test } from '@playwright/test'
import { sessionFile } from './demo'
import { openSettings, overflow } from './settings'

test.describe('Einstellungen am Handy', () => {
  test.use({ storageState: async ({}, use) => { await use(sessionFile('admin')) } })

  test('goes from the overview to a person and back', async ({ page }) => {
    await openSettings(page, '', 'Einstellungen')
    await page.getByRole('main').getByRole('link', { name: /^Personen/ }).tap()
    await page.getByRole('link', { name: /Jan Keller/ }).tap()
    await expect(page.getByRole('heading', { name: 'Jan Keller' })).toBeVisible()
    // List and person follow each other instead of sharing the narrow screen.
    await expect(page.getByRole('searchbox', { name: 'Person suchen' })).toBeHidden()
    await page.getByRole('button', { name: 'Rechte', exact: true }).tap()
    await expect(page.getByRole('heading', { name: 'Was darf Jan?' })).toBeVisible()
    await page.getByRole('main').getByRole('link', { name: 'Personen' }).tap()
    await expect(page.getByRole('searchbox', { name: 'Person suchen' })).toBeVisible()
  })

  test('keeps the effect of a role in view', async ({ page }) => {
    await openSettings(page, '/people', 'Personen')
    await page.getByRole('link', { name: /Jan Keller/ }).tap()
    await page.getByRole('button', { name: 'Rollen in Jugendfeuerwehr Musterstadt-Mitte ändern' }).tap()
    const dialog = page.getByRole('dialog')
    await dialog.getByText('Jugendleiter', { exact: true }).tap()
    await expect(dialog.getByText(/^\d+ Rechte weniger$/)).toBeInViewport()
    await expect(dialog.getByRole('button', { name: 'Übernehmen' })).toBeInViewport()
    await dialog.getByRole('button', { name: 'Abbrechen' }).tap()
    await expect(dialog).toBeHidden()
    await expect(page.getByText('Jugendleiter', { exact: true })).toBeVisible()
  })

  test('offers levels and saving in reach of the thumb', async ({ page }) => {
    await openSettings(page, '/roles', 'Rollen')
    await page.getByRole('link', { name: /^Betreuer/ }).tap()
    await page.getByRole('button', { name: /^Mitglieder/ }).tap()
    const edit = page.getByRole('group', { name: 'Rechte für Mitglieder', exact: true }).getByRole('button', { name: 'Bearbeiten' })
    expect((await edit.boundingBox())!.height).toBeGreaterThanOrEqual(44)
    await edit.tap()
    // Not hidden behind the bar with the modules.
    const discard = page.locator('.save-bar').getByRole('button', { name: 'Verwerfen' })
    await expect(discard).toBeInViewport({ ratio: 1 })
    await discard.tap()
    await expect(page.locator('.save-bar')).toBeHidden()
  })

  test('keeps every page as wide as the screen', async ({ page }) => {
    // 21 pages, each until the network is idle: close to the usual 30 seconds on the CI machines.
    test.slow()
    for (const id of ['', 'people', 'roles', 'departments', 'general', 'vocabulary', 'login', 'privacy', 'setup', 'catalog', 'member', 'service', 'training', 'order', 'email', 'push', 'email-templates', 'security', 'ldap', 'oidc', 'operations']) {
      await page.goto(`/settings/${id}`)
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
      await page.waitForLoadState('networkidle')
      expect(await overflow(page), id).toBeLessThanOrEqual(0)
    }
  })
})
