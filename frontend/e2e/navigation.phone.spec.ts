import { expect, test, type Page } from '@playwright/test'
import { sessionFile } from './demo'
import { useDepartment } from './members'
import { overflow } from './settings'

const bar = (page: Page) => page.getByRole('navigation', { name: 'Schnellzugriff' })
const menu = (page: Page) => page.getByRole('navigation', { name: 'Alle Bereiche' })

test.describe('Menü am Handy', () => {
  test.use({ storageState: async ({}, use) => { await use(sessionFile('admin')) } })
  test.beforeEach(async ({ page }) => {
    await useDepartment(page, 'Mitte')
    // The button of the Vue devtools covers the middle of the bar; it only exists in development.
    await page.addInitScript(() => document.addEventListener('DOMContentLoaded', () => {
      const style = document.createElement('style')
      style.textContent = '#__vue-devtools-container__ { display: none }'
      document.head.append(style)
    }))
  })

  test('reaches every module in one step and opens at the current area', async ({ page }) => {
    await page.goto('/eingang')
    await bar(page).getByRole('button', { name: 'Menü' }).tap()
    // The bar stays in reach while the menu is open.
    for (const name of ['Start', /^Eingang/, 'Mitglieder']) await expect(bar(page).getByRole('link', { name })).toBeInViewport()
    await menu(page).getByRole('link', { name: 'Bestand' }).tap()
    await expect(page.getByRole('heading', { name: 'Bestand', level: 1 })).toBeVisible()
    await expect(menu(page)).toBeHidden()

    await page.getByRole('button', { name: 'Bereich Material, im Menü zeigen' }).tap()
    await expect(menu(page).getByRole('link', { name: 'Bestand' })).toBeInViewport()
    await expect(menu(page).getByRole('link', { name: 'Bestand' })).toHaveAttribute('aria-current', 'page')
    await expect(menu(page).getByText('Du bist hier')).toBeInViewport()
    expect(await overflow(page)).toBeLessThanOrEqual(0)
    await page.keyboard.press('Escape')
    await expect(menu(page)).toBeHidden()
    await expect(bar(page).getByRole('button', { name: 'Menü' })).toBeFocused()
  })

  test('keeps the pages of the area Material as wide as the screen', async ({ page }) => {
    for (const path of ['inventory', 'inventory/lending', 'inventory/loans', 'inventory/stock', 'inventory/items', 'inventory/history', 'orders']) {
      await page.goto(`/${path}`)
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
      await page.waitForLoadState('networkidle')
      expect(await overflow(page), path).toBeLessThanOrEqual(0)
    }
  })

  test('puts the chosen module in the middle of the bar and keeps it', async ({ page }) => {
    const choose = async (option: string) => {
      await bar(page).getByRole('button', { name: 'Menü' }).tap()
      await menu(page).getByRole('button', { name: 'Mittlere Taste wählen' }).tap()
      const dialog = page.getByRole('dialog', { name: 'Mittlere Taste wählen' })
      await dialog.getByRole('radio', { name: option }).tap()
      await dialog.getByRole('button', { name: 'Übernehmen' }).tap()
      await expect(dialog).toBeHidden()
    }
    await page.goto('/eingang')
    await choose('Ausbildung')
    await expect(bar(page).getByRole('link', { name: 'Ausbildung' })).toBeVisible()
    await page.reload()
    await bar(page).getByRole('link', { name: 'Ausbildung' }).tap()
    await expect(page).toHaveURL(/\/training$/)
    await choose('Automatisch')
    await expect(bar(page).getByRole('link', { name: 'Mitglieder' })).toBeVisible()
  })
})
