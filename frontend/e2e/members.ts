import { expect, type Page } from '@playwright/test'

/** The member page with a defined state; parameters in the address win over what the account saved before. */
export async function openMembers(page: Page, parameters: Record<string, string> = {}) {
  await page.goto(`/members?${new URLSearchParams({ view: 'standard', rows: '20', ...parameters })}`)
  await expect(page.getByText(/^\d+ Mitglied(er)?( in .+)?$/)).toBeVisible()
}

export async function matchCount(page: Page): Promise<number> {
  return Number.parseInt((await page.getByText(/^\d+ Mitglied(er)?( in .+)?$/).textContent()) ?? '', 10)
}

/** Work in the department "Mitte"; the choice lives in the browser like for a real account. */
export async function useDepartment(page: Page, name: string) {
  const response = await page.request.get('/api/v1/departments/')
  const { results } = (await response.json()) as { results: { id: number; name: string }[] }
  const department = results.find((entry) => entry.name.includes(name))!
  await page.addInitScript((id) => localStorage.setItem('activeDepartmentId', String(id)), department.id)
}
