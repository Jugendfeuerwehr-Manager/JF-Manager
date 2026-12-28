import { expect, test, type Page } from '@playwright/test'
import { sessionFile } from './demo'
import { openMembers, useDepartment } from './members'

const areas = (page: Page) => page.getByRole('navigation', { name: 'Bereiche' })

/** A server that does not answer until the test says so. */
function held() {
  let release = () => {}
  const released = new Promise<void>((resolve) => { release = resolve })
  return { release, released }
}

test.describe('Wechsel zwischen Seiten', () => {
  test.use({ storageState: async ({}, use) => { await use(sessionFile('betreuer.mitte')) } })
  test.beforeEach(async ({ page }) => { await useDepartment(page, 'Mitte') })

  test('returns to the list at once and to the same place', async ({ page }) => {
    // Named columns stay in the address. Without them, going back shows what an earlier test saved for this account.
    await openMembers(page, { columns: 'age,status' })
    const rows = page.locator('.p-datatable-tbody tr')
    await expect(rows).toHaveCount(20)
    const wanted = rows.nth(15)
    const text = await wanted.innerText()
    await page.evaluate(() => window.scrollTo(0, 500))
    await expect.poll(() => page.evaluate(() => window.scrollY)).toBe(500)
    // Clicked in the page: Playwright would scroll the row into view first.
    await wanted.evaluate((row: HTMLElement) => row.click())
    await expect(page).toHaveURL(/\/members\/\d+$/)
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    expect(await page.evaluate(() => window.scrollY)).toBe(0)

    // From here on the server is silent; the list must not need it.
    const server = held()
    await page.route(/\/api\/v1\/members\/\?/, async (route) => { await server.released; await route.continue() })
    await page.goBack()
    await expect(rows).toHaveCount(20)
    expect(await wanted.innerText()).toBe(text)
    await expect.poll(() => page.evaluate(() => window.scrollY)).toBe(500)
    server.release()
  })

  test('leads back over the link in the app to the same page and place', async ({ page }) => {
    await openMembers(page, { columns: 'age,status', rows: '10', offset: '10' })
    const rows = page.locator('.p-datatable-tbody tr')
    await expect(rows).toHaveCount(10)
    const text = await rows.nth(8).innerText()
    const bottom = await page.evaluate(() => { window.scrollTo(0, 300); return window.scrollY })
    expect(bottom).toBeGreaterThan(100)
    await rows.nth(8).evaluate((row: HTMLElement) => row.click())
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    await page.locator('.page-back').click()
    await expect(page).toHaveURL(/\/members\?.*offset=10/)
    await expect(rows).toHaveCount(10)
    expect(await rows.nth(8).innerText()).toBe(text)
    await expect.poll(() => page.evaluate(() => window.scrollY)).toBe(bottom)
  })

  test('takes over what changed meanwhile without a reload', async ({ page }) => {
    await openMembers(page)
    const rows = page.locator('.p-datatable-tbody tr')
    await expect(rows).toHaveCount(20)
    await areas(page).getByRole('link', { name: 'Dienste', exact: true }).click()
    await expect(page.getByRole('heading', { name: 'Dienstbuch', level: 1 })).toBeVisible()

    await page.route(/\/api\/v1\/members\/\?/, async (route) => {
      const response = await route.fetch()
      const body = (await response.json()) as { results: { full_name: string }[] }
      body.results[0]!.full_name = 'Neu Hinzugekommen'
      await route.fulfill({ response, json: body })
    })
    await areas(page).getByRole('link', { name: 'Mitglieder', exact: true }).click()
    await expect(rows).toHaveCount(20)
    await expect(page.getByText('Neu Hinzugekommen')).toBeVisible()
  })

  test('opens pages without waiting for the settings', async ({ page }) => {
    const server = held()
    await page.route('**/api/v1/settings/permissions/**', async (route) => { await server.released; await route.continue() })
    await page.goto('/eingang')
    await areas(page).getByRole('link', { name: 'Dienste', exact: true }).click()
    await expect(page.getByRole('heading', { name: 'Dienstbuch', level: 1 })).toBeVisible()
    server.release()
  })
})

test.describe('Seitenleiste', () => {
  test.use({ storageState: async ({}, use) => { await use(sessionFile('admin')) } })
  test.beforeEach(async ({ page }) => { await useDepartment(page, 'Mitte') })

  test('shows only the pages of the open area', async ({ page }) => {
    await page.goto('/eingang')
    await expect(areas(page).getByRole('link', { name: 'Bestellungen' })).toBeHidden()
    await areas(page).getByRole('link', { name: 'Material' }).click()
    await expect(page.getByRole('heading', { name: 'Inventar', level: 1 })).toBeVisible()
    await areas(page).getByRole('link', { name: 'Stammdaten' }).click()
    await page.getByRole('navigation', { name: 'Seiten in Stammdaten' }).getByRole('link', { name: 'Lagerorte' }).click()
    await expect(page).toHaveURL(/\/inventory\/locations$/)
    await expect(areas(page).getByRole('link', { name: 'Stammdaten' })).toHaveAttribute('aria-current', 'page')
  })

  test('opens the pages of another area beside the bar when the mouse rests there', async ({ page }) => {
    await page.goto('/eingang')
    await areas(page).getByRole('link', { name: 'Dienste', exact: true }).hover()
    await areas(page).getByRole('link', { name: 'Ausbildung' }).click()
    await expect(page).toHaveURL(/\/training$/)
    await page.mouse.move(900, 500)
    await areas(page).getByRole('link', { name: 'Material' }).hover()
    await expect(areas(page).getByRole('link', { name: 'Bestellungen' })).toBeVisible()
    await page.keyboard.press('Escape')
    await expect(areas(page).getByRole('link', { name: 'Bestellungen' })).toBeHidden()
  })

  test('stays narrow after a reload and still leads everywhere', async ({ page }) => {
    await page.goto('/eingang')
    await areas(page).getByRole('button', { name: 'Leiste schmal machen' }).click()
    await page.reload()
    expect((await areas(page).boundingBox())!.width).toBeLessThan(80)
    // The name also says how much is waiting as soon as the numbers are loaded.
    await areas(page).getByRole('link', { name: /^Mitglieder/ }).click()
    // The page transition covers the bar for a moment; the menu stays while the mouse rests there.
    await expect(page.getByRole('heading', { name: 'Mitglieder', level: 1 })).toBeVisible()
    await page.waitForTimeout(1500)
    await areas(page).getByRole('link', { name: 'Eltern' }).click()
    await expect(page.getByRole('heading', { name: 'Eltern', level: 1 })).toBeVisible()
  })

  test('keeps old addresses of the inventory', async ({ page }) => {
    await page.goto('/inventory?tab=orders')
    await expect(page).toHaveURL(/\/orders$/)
    await page.goto('/inventory?tab=history')
    await expect(page).toHaveURL(/\/inventory\/history$/)
  })
})
