import { expect, test, type Page } from '@playwright/test'
import { sessionFile } from './demo'
import { matchCount, openMembers, useDepartment } from './members'

const strip = (page: Page) => page.getByRole('group', { name: 'Filter', exact: true })

test.describe('Mitgliederliste am Handy', () => {
  test.use({ storageState: async ({}, use) => { await use(sessionFile('jugendwart')) } })
  test.beforeEach(async ({ page }) => { await useDepartment(page, 'Mitte') })

  test('filters step by step with the number of matches in view', async ({ page }) => {
    await openMembers(page)
    const everyone = await matchCount(page)
    await strip(page).getByRole('button', { name: 'Filter', exact: true }).tap()
    const sheet = page.getByRole('dialog')
    await sheet.getByRole('button', { name: 'Alter' }).tap()
    await sheet.getByLabel('Ab', { exact: true }).fill('14')
    const show = sheet.getByRole('button', { name: /^\d+ Mitglied(er)? anzeigen$/ })
    await expect.poll(async () => Number.parseInt((await show.textContent()) ?? '', 10)).toBeLessThan(everyone)
    await sheet.getByRole('button', { name: 'Alle Filter' }).tap()
    await expect(sheet.getByRole('button', { name: /Alter.*ab 14 Jahre/ })).toBeVisible()
    await show.tap()
    await expect(sheet).toBeHidden()

    // The active filter stands first in the strip and goes with one tap.
    await strip(page).getByRole('button', { name: 'Filter Alter entfernen' }).tap()
    await expect.poll(() => matchCount(page)).toBe(everyone)
  })

  test('keeps the page as wide as the screen', async ({ page }) => {
    await openMembers(page, { columns: 'age,group,status,joined,mobile,email,qualifications' })
    await expect(page.locator('.member-row').first()).toBeVisible()
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
    expect(overflow).toBeLessThanOrEqual(0)
  })

  test('saves a view', async ({ page }) => {
    await openMembers(page, { 'age.min': '10' })
    await page.getByRole('button', { name: 'Ansicht speichern' }).tap()
    await page.getByLabel('Name', { exact: true }).fill('Handyansicht')
    await page.getByRole('dialog').getByRole('button', { name: 'Speichern', exact: true }).tap()
    await expect(page.getByRole('button', { name: 'Ansicht: Handyansicht' })).toBeVisible()
    await expect(page.getByRole('button', { name: 'Ansicht speichern' })).toBeHidden()
  })

  test('shows the fields set for the department on the cards', async ({ page }) => {
    await openMembers(page)
    await expect(page.locator('.member-row').first()).toContainText(/\d+ J\. · /)
    await page.getByRole('button', { name: 'Spalten wählen' }).tap()
    await page.getByRole('button', { name: /^Handykarten einstellen/ }).tap()
    const dialog = page.getByRole('dialog', { name: 'Handykarten einstellen' })
    await dialog.getByLabel('Eigene Auswahl für diese Abteilung').check()
    await dialog.getByRole('combobox', { name: 'Zweite Angabe' }).tap()
    await page.getByRole('searchbox', { name: 'Suchen …' }).fill('Eintritt')
    await page.getByRole('option', { name: 'Eintritt' }).click()
    await expect(dialog.getByRole('combobox', { name: 'Zweite Angabe' })).toHaveText('Eintritt')
    await dialog.getByRole('button', { name: 'Speichern' }).tap()
    await expect(dialog.getByText('Gespeichert')).toBeVisible()
    await page.keyboard.press('Escape')
    await expect(page.locator('.member-row').first()).toContainText('Eintritt')
    await expect(page.locator('.member-row').first()).not.toContainText('Gruppe')
  })
})
