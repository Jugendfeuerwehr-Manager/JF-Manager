import { expect, test, type Page } from '@playwright/test'
import { sessionFile } from './demo'
import { useDepartment } from './members'

/** Through the menu: "back" only closes a window on pages that were opened inside the app. */
async function openVouchers(page: Page) {
  await page.goto('/eingang')
  await page.getByRole('navigation', { name: 'Schnellzugriff' }).getByRole('button', { name: 'Menü' }).tap()
  await page.getByRole('navigation', { name: 'Alle Bereiche' }).getByRole('link', { name: 'Voucher' }).tap()
  await expect(page).toHaveURL(/\/aufnahme\/voucher$/)
  await page.waitForLoadState('networkidle')
}

const box = async (page: Page) => (await page.getByRole('dialog').boundingBox())!

test.describe('Fenster am Handy', () => {
  test.use({ storageState: async ({}, use) => { await use(sessionFile('admin')) } })
  test.beforeEach(async ({ page }) => { 
    await useDepartment(page, 'Mitte')
    // The button of the Vue devtools covers the bar; it only exists in development.
    await page.addInitScript(() => document.addEventListener('DOMContentLoaded', () => {
      const style = document.createElement('style')
      style.textContent = '#__vue-devtools-container__ { display: none }'
      document.head.append(style)
    }))
  })

  test('shows a form as a page, with the buttons in reach, and closes it with back', async ({ page }) => {
    await openVouchers(page)
    await page.getByRole('button', { name: 'Voucher erstellen' }).tap()
    const dialog = page.getByRole('dialog', { name: 'Voucher erstellen' })
    await expect(dialog.getByRole('button', { name: 'Erstellen', exact: true })).toBeInViewport({ ratio: 1 })
    const { width, height } = page.viewportSize()!
    await expect.poll(() => box(page)).toEqual({ x: 0, y: 0, width, height })

    await page.goBack()
    await expect(dialog).toBeHidden()
    await expect(page).toHaveURL(/\/aufnahme\/voucher$/)
  })

  test('keeps the one-time code open until "Fertig"', async ({ page }) => {
    await openVouchers(page)
    await page.getByRole('button', { name: 'Voucher erstellen' }).tap()
    await page.getByRole('dialog').getByRole('button', { name: 'Erstellen', exact: true }).tap()
    const created = page.getByRole('dialog', { name: /^Voucher für/ })
    await expect(created).toBeVisible()
    await page.goBack()
    await page.keyboard.press('Escape')
    await expect(created).toBeVisible()
    await created.getByRole('button', { name: 'Fertig' }).tap()
    await expect(created).toBeHidden()
  })

  test('brings a short input up from the bottom edge, as wide as the screen', async ({ page }) => {
    await page.goto('/groups')
    await page.getByRole('button', { name: 'Gruppe anlegen' }).tap()
    await expect(page.getByRole('dialog', { name: 'Gruppe anlegen' })).toBeVisible()
    const { width, height } = page.viewportSize()!
    await expect.poll(async () => {
      const sheet = await box(page)
      return { x: sheet.x, width: sheet.width, bottom: Math.round(sheet.y + sheet.height) }
    }).toEqual({ x: 0, width, bottom: height })
  })
})
