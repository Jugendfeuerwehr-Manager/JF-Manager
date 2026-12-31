import { expect, test, type Page } from '@playwright/test'
import { sessionFile } from './demo'
import { useDepartment } from './members'
import { confirmed, openSettings } from './settings'

const dialog = (page: Page) => page.getByRole('dialog', { name: 'Kalender-Link der Abteilung' })

test.describe('Kalender-Link der Abteilung', () => {
  test.use({ storageState: async ({}, use) => { await use(sessionFile('admin')) } })

  test('another system reads the services until the link is revoked', async ({ page, playwright, baseURL }) => {
    await openSettings(page, '/service', 'Dienste')
    const allowed = page.getByLabel('Kalender-Abo erlauben')
    if (!await allowed.isChecked()) {
      await allowed.check()
      await confirmed(page, 'admin', () => page.getByRole('button', { name: 'Speichern', exact: true }).first().click(), page.getByText(/gespeichert/i).first())
    }

    await useDepartment(page, 'Mitte')
    await page.goto('/training')
    await page.getByRole('button', { name: 'Kalender-Link' }).click()
    await dialog(page).getByLabel(/^Name, z\. B\./).fill('Monitor Fahrzeughalle')
    const address = dialog(page).getByLabel('Kalender-Link: Adresse')
    await confirmed(page, 'admin', () => dialog(page).getByRole('button', { name: 'Link anlegen' }).click(), address)
    const path = new URL(await address.inputValue()).pathname

    // Without any cookie, like alarm software.
    const outside = await playwright.request.newContext({ baseURL, storageState: { cookies: [], origins: [] } })
    const text = async () => (await (await outside.get(path)).text()).replaceAll('\r\n ', '')
    const calendar = await text()
    expect(calendar).toContain('SUMMARY:Stationsausbildung')
    expect(calendar).toContain('DESCRIPTION:Stationsausbildung mit Wechsel')
    for (const absent of ['Führungsbesprechung', 'Planungsabend', '(+)', '(-)', '(?)']) expect(calendar).not.toContain(absent)

    await dialog(page).getByRole('button', { name: 'Fertig' }).click()
    await expect(address).toBeHidden()

    // Take one exercise out in the planner.
    const title = 'Stationsausbildung Wasserförderung'
    expect(calendar).toContain(`SUMMARY:${title}`)
    await page.goto('/training')
    await page.getByRole('button', { name: 'Liste' }).click()
    await page.getByRole('button', { name: `${title} öffnen` }).first().click()
    await page.getByRole('button', { name: 'Weitere Aktionen' }).click()
    await page.getByRole('menuitem', { name: 'Einstellungen der Übung' }).click()
    const form = page.getByRole('dialog', { name: 'Training bearbeiten' })
    await form.getByLabel('Im Kalender-Link der Abteilung zeigen').uncheck()
    await form.getByRole('button', { name: 'Übernehmen' }).click()
    await page.getByRole('button', { name: 'Speichern', exact: true }).first().click()
    await expect.poll(async () => (await text()).split(`SUMMARY:${title}`).length).toBe(calendar.split(`SUMMARY:${title}`).length - 1)

    await page.goto('/training')
    await page.getByRole('button', { name: 'Kalender-Link' }).click()
    await expect(dialog(page).getByText(/zuletzt abgerufen/)).toBeVisible()
    await dialog(page).getByRole('button', { name: 'Kalender-Link Monitor Fahrzeughalle widerrufen' }).click()
    await page.getByRole('button', { name: 'Widerrufen', exact: true }).last().click()
    await expect(dialog(page).getByText('Der Kalender-Link wurde widerrufen.')).toBeVisible()
    expect((await outside.get(path)).status()).toBe(404)
    await outside.dispose()
  })
})

test('people who only plan or supervise do not see the calendar link', async ({ browser }) => {
  const context = await browser.newContext({ storageState: sessionFile('betreuer.mitte') })
  const page = await context.newPage()
  await page.goto('/training')
  await expect(page.getByRole('button', { name: 'Liste' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Kalender-Link' })).toHaveCount(0)
  await context.close()
})
