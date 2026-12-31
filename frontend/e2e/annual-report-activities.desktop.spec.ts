import { expect, test, type Page } from '@playwright/test'
import { sessionFile } from './demo'

test.use({ storageState: sessionFile('jugendwart') })

const open = (page: Page, tab: string) => page.getByRole('navigation', { name: 'Bereiche der Jahresmeldung' }).getByRole('button', { name: tab })

/** A held service without a category, so the test does not depend on the day it runs. */
async function createService(page: Page, topic: string) {
  const { results } = await (await page.request.get('/api/v1/departments/')).json()
  const department = results.find(({ code }: { code: string }) => code === 'mitte')
  const start = new Date(Date.now() - 3 * 60 * 1000)
  const csrf = (await page.context().cookies()).find(({ name }) => name.includes('csrf'))?.value ?? ''
  const response = await page.request.post('/api/v1/servicebook/services/', {
    data: { topic, department: department.id, start: start.toISOString(), end: new Date(Date.now() - 60 * 1000).toISOString() },
    headers: { 'X-CSRFToken': csrf, Referer: page.url() },
  })
  expect(response.status(), await response.text()).toBe(201)
  return start.getFullYear()
}

test('Dienste zuordnen ändert die Zahlen der Jahresmeldung', async ({ page }) => {
  await page.goto('/mitglieder/jahresmeldung')
  const year = await createService(page, 'Kegeln im Vereinsheim')
  await page.reload()
  // Until March the page opens with the previous year.
  await page.getByLabel('Berichtsjahr', { exact: true }).selectOption(String(year))
  await expect(page.getByText('Noch offen für das Portal:')).toBeVisible()

  await open(page, 'Aktivitäten Anzahl').click()
  const misc = page.getByLabel('Anzahl Gruppenabende pro Jahr / Sonstiges')
  const before = Number(await misc.inputValue())
  await open(page, 'Dienste zuordnen').click()
  await page.getByRole('combobox', { name: /^Kegeln im Vereinsheim .* zählt als$/ }).selectOption('misc')
  await open(page, 'Aktivitäten Anzahl').click()
  await expect(misc).toHaveValue(String(before + 1))

  await open(page, 'Aktivitäten').first().click()
  await page.getByRole('group', { name: 'Wettbewerbe: Bundeswettbewerb' }).getByRole('button', { name: 'Ja' }).click()
  await page.reload()
  await page.getByLabel('Berichtsjahr', { exact: true }).selectOption(String(year))
  await open(page, 'Aktivitäten').first().click()
  await expect(page.getByRole('group', { name: 'Wettbewerbe: Bundeswettbewerb' }).getByRole('button', { name: 'Ja' })).toHaveAttribute('aria-pressed', 'true')
})

test.describe('als Administration', () => {
  test.use({ storageState: sessionFile('admin') })

  test('Das Modul lässt sich für alle ausschalten und wieder einschalten', async ({ page }) => {
    const failures: string[] = []
    page.on('response', (response) => { if (response.status() >= 500) failures.push(response.url()) })
    const toggle = page.getByRole('switch', { name: 'Jahresmeldung (Deutsche Jugendfeuerwehr)' })
    const entry = page.getByRole('link', { name: 'Jahresmeldung', exact: true })
    async function flip() {
      await page.goto('/settings/modules')
      await toggle.click()
      await page.getByRole('button', { name: 'Speichern' }).click()
      await expect(page.getByText('Einstellungen gespeichert.')).toBeVisible()
      await page.goto('/members')
    }
    await flip()
    await expect(page.getByRole('link', { name: 'Gruppen', exact: true })).toBeVisible()
    await expect(entry).toHaveCount(0)
    await page.goto('/mitglieder/jahresmeldung')
    await expect(page.getByText('Die Jahresmeldung ist ausgeschaltet')).toBeVisible()
    // Neither the service form nor the training planner asks about the statistics any more.
    for (const [path, heading] of [['/servicebook/create', 'Nachbereitung'], ['/training', 'Ausbildung']]) {
      await page.goto(path)
      await expect(page.getByRole('heading', { name: heading }).first()).toBeVisible()
      await expect(page.getByText(/Jahresmeldung|Statistik|Das war auch/)).toHaveCount(0)
    }
    await flip()
    await expect(entry).toBeVisible()
    expect(failures).toEqual([])
  })
})
