import type { Page } from '@playwright/test'

/** Opens the participants of a demo exercise from the list of exercises, as people do. */
export async function openParticipation(page: Page, title: string) {
  await page.goto('/training')
  await page.getByRole('button', { name: 'Liste' }).click()
  await page.getByRole('link', { name: new RegExp(`^Teilnahme ${title}`) }).first().click()
  await page.getByRole('group', { name: 'Personengruppe' }).waitFor()
}

export const viewSwitch = (page: Page) => page.getByRole('group', { name: 'Ansicht der Übung' })
