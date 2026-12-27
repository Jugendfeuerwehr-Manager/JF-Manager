import { expect, test } from '@playwright/test'
import { sessionFile } from './demo'
import { openMembers, useDepartment } from './members'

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

  test('takes over what changed meanwhile without a reload', async ({ page }) => {
    await openMembers(page)
    const rows = page.locator('.p-datatable-tbody tr')
    await expect(rows).toHaveCount(20)
    await page.getByRole('link', { name: 'Dienstbuch' }).first().click()
    await expect(page.getByRole('heading', { name: 'Dienstbuch', level: 1 })).toBeVisible()

    await page.route(/\/api\/v1\/members\/\?/, async (route) => {
      const response = await route.fetch()
      const body = (await response.json()) as { results: { full_name: string }[] }
      body.results[0]!.full_name = 'Neu Hinzugekommen'
      await route.fulfill({ response, json: body })
    })
    await page.getByRole('link', { name: 'Mitglieder' }).first().click()
    await expect(rows).toHaveCount(20)
    await expect(page.getByText('Neu Hinzugekommen')).toBeVisible()
  })

  test('opens pages without waiting for the settings', async ({ page }) => {
    const server = held()
    await page.route('**/api/v1/settings/permissions/**', async (route) => { await server.released; await route.continue() })
    await page.goto('/eingang')
    await page.getByRole('link', { name: 'Dienstbuch' }).first().click()
    await expect(page.getByRole('heading', { name: 'Dienstbuch', level: 1 })).toBeVisible()
    server.release()
  })
})
