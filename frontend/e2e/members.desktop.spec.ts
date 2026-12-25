import { expect, test, type Page } from '@playwright/test'
import { sessionFile, type Account } from './demo'
import { matchCount, openMembers, useDepartment } from './members'

const headers = (page: Page) => page.locator('th[draggable="true"]')
const filterChip = (page: Page, name: string) => page.getByRole('group', { name: 'Filter', exact: true }).getByRole('button', { name: new RegExp(`^${name}`) })

test.describe('Mitgliedertabelle', () => {
  test.use({ storageState: async ({}, use) => { await use(sessionFile('jugendwart')) } })
  test.beforeEach(async ({ page }) => { await useDepartment(page, 'Mitte') })

  test('shows, moves and remembers columns', async ({ page }) => {
    await openMembers(page)
    await page.getByRole('button', { name: 'Spalten wählen' }).click()
    await page.getByRole('button', { name: 'Eintritt einblenden' }).click()
    await page.getByRole('button', { name: 'Fertig' }).click()
    await expect(headers(page)).toHaveText(['Alter', 'Gruppen', 'Status', 'Eintritt'])

    await headers(page).nth(3).dragTo(headers(page).nth(0), { targetPosition: { x: 5, y: 10 } })
    await expect(headers(page)).toHaveText(['Eintritt', 'Alter', 'Gruppen', 'Status'])

    const saved = page.waitForResponse((response) => response.url().includes('/list-preferences/') && response.request().method() === 'POST')
    await page.getByRole('columnheader', { name: 'Alter' }).click()
    await saved
    await page.goto('/members')
    await expect(headers(page)).toHaveText(['Eintritt', 'Alter', 'Gruppen', 'Status'])
  })

  test('offers the filters of the shown columns', async ({ page }) => {
    await openMembers(page, { columns: 'age' })
    const everyone = await matchCount(page)
    await expect(filterChip(page, 'Gruppen')).toHaveCount(0)
    await filterChip(page, 'Alter').click()
    await page.getByLabel('Ab', { exact: true }).fill('14')
    await expect(filterChip(page, 'Alter')).toContainText('ab 14 Jahre')
    await expect.poll(() => matchCount(page)).toBeLessThan(everyone)
    const ages = await page.locator('tbody tr td:last-child').evaluateAll((cells) => cells.length)
    expect(ages).toBeGreaterThan(0)
    await page.keyboard.press('Escape')
    await page.getByRole('button', { name: 'Filter Alter entfernen' }).click()
    await expect.poll(() => matchCount(page)).toBe(everyone)
  })

  test('combines several qualifications with an expiry window', async ({ page }) => {
    await openMembers(page, { columns: 'qualifications' })
    await filterChip(page, 'Qualifikationen').click()
    const dialog = page.getByRole('dialog')
    await dialog.getByLabel('Erste-Hilfe-Ausbildung').check()
    const withFirstAid = page.waitForResponse((response) => response.url().includes('qualifications='))
    await withFirstAid
    const one = await matchCount(page)
    await dialog.getByLabel('Jugendflamme Stufe 1').check()
    await expect(filterChip(page, 'Qualifikationen')).toContainText('Erste-Hilfe-Ausbildung oder Jugendflamme Stufe 1, gültig')
    await expect.poll(() => matchCount(page)).toBeGreaterThan(one)

    await dialog.getByRole('button', { name: 'Alle gewählten' }).click()
    await expect.poll(() => matchCount(page)).toBeLessThanOrEqual(one)
    await dialog.getByRole('button', { name: 'Mindestens eine' }).click()
    await dialog.getByLabel('Läuft bald ab').check()
    await dialog.getByLabel('Anzahl der Tage').fill('90')
    await expect(filterChip(page, 'Qualifikationen')).toContainText('läuft in 90 Tagen ab')
    await expect.poll(() => new URL(page.url()).searchParams.get('qualifications.days')).toBe('90')

    await dialog.getByRole('button', { name: 'Als Spalten zeigen' }).click()
    await expect(headers(page)).toHaveText(['Alle Qualifikationen', 'Erste-Hilfe-Ausbildung', 'Jugendflamme Stufe 1'])
  })

  test('shares a view with the department, readers cannot change it', async ({ page, browser }) => {
    await openMembers(page, { columns: 'age,joined', 'age.min': '12' })
    await page.getByRole('button', { name: 'Ansicht speichern' }).click()
    await page.getByLabel('Name', { exact: true }).fill('Ab zwölf')
    await page.getByLabel(/^Für alle in/).check()
    await page.getByRole('dialog').getByRole('button', { name: 'Speichern', exact: true }).click()
    await expect(page.getByRole('button', { name: 'Ansicht: Ab zwölf' })).toBeVisible()

    const reader = await browser.newContext({ storageState: sessionFile('betreuer.mitte' satisfies Account) })
    const other = await reader.newPage()
    await useDepartment(other, 'Mitte')
    await openMembers(other)
    await other.getByRole('button', { name: /^Ansicht:/ }).click()
    await other.getByRole('menuitem', { name: 'Ab zwölf' }).click()
    await expect(headers(other)).toHaveText(['Alter', 'Eintritt'])
    await expect(filterChip(other, 'Alter')).toContainText('ab 12 Jahre')
    await other.getByRole('button', { name: 'Ansicht: Ab zwölf' }).click()
    await expect(other.getByRole('menuitem', { name: 'Als neue Ansicht speichern …' })).toBeVisible()
    await expect(other.getByRole('menuitem', { name: /Löschen|Umbenennen|freigeben|Nur noch/ })).toHaveCount(0)
    await reader.close()
  })

  test('finds card numbers only with the right to see them', async ({ page, browser }) => {
    await openMembers(page, { search: 'JF-MITTE-001' })
    await expect.poll(() => matchCount(page)).toBe(1)
    const reader = await browser.newContext({ storageState: sessionFile('betreuer.mitte') })
    const other = await reader.newPage()
    await useDepartment(other, 'Mitte')
    await openMembers(other, { search: 'JF-MITTE-001' })
    await expect(other.getByText('Keine Mitglieder gefunden')).toBeVisible()
    await reader.close()
  })
})
