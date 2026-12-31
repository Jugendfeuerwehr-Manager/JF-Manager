import { expect, test } from '@playwright/test'
import { sessionFile } from './demo'
import { openParticipation, viewSwitch } from './participation'

test.describe('Teilnahme am Computer', () => {
  test.use({ storageState: async ({}, use) => { await use(sessionFile('admin')) } })

  test('keeps the switch in place between plan and participants', async ({ page }) => {
    await openParticipation(page, 'Stationsausbildung')
    // The badge for new responses goes once they count as seen, which narrows the switch.
    await expect(viewSwitch(page).getByRole('button', { name: 'Teilnahme', exact: true })).toBeVisible()
    const before = await viewSwitch(page).boundingBox()
    await viewSwitch(page).getByRole('button', { name: 'Ablauf' }).click()
    await expect(page).toHaveURL(/\/plan$/)
    await expect(page.getByRole('button', { name: 'Speichern' })).toBeVisible()
    const after = await viewSwitch(page).boundingBox()
    expect(Math.abs(after!.x - before!.x)).toBeLessThan(2)
    expect(Math.abs(after!.y - before!.y)).toBeLessThan(2)
  })

  test('assigns by dragging and publishes', async ({ page }) => {
    await openParticipation(page, 'Aufbau Zeltlager')
    const remove = page.getByRole('button', { name: /zurück zu den Bewerbungen$/ }).first()
    const name = (await remove.getAttribute('aria-label'))!.replace(' zurück zu den Bewerbungen', '')
    await remove.click()
    const card = page.getByRole('article', { name })
    await expect(card).toBeVisible()
    await card.dragTo(page.locator('.zone').first())
    await expect(card).toHaveCount(0)
    await expect(page.getByRole('button', { name: `${name} zurück zu den Bewerbungen` })).toBeVisible()
  })

  test('shows the settings next to the answers and opens one directly', async ({ page }) => {
    await openParticipation(page, 'Brandsicherheitswache')
    await page.getByRole('link', { name: /^Fristen/ }).click()
    await expect(page).toHaveURL(/section=deadlines/)
    await expect(page.getByLabel('Abmeldeschluss')).toBeInViewport()
  })
})
