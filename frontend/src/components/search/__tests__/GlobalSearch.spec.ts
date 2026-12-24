import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import GlobalSearch from '../organisms/GlobalSearch.vue'
import { useDepartmentsStore } from '@/stores/departments'
import { useSearchStore } from '@/stores/search'
import type { SearchResponse, SearchResult } from '@/types/search'

const api = vi.hoisted(() => ({ search: vi.fn(), preview: vi.fn(), recent: vi.fn() }))
vi.mock('@/api/search', () => ({ searchApi: api }))
vi.mock('@/api', () => ({ default: {}, onSessionProblem: vi.fn() }))
const { push, toast, route } = vi.hoisted(() => ({ push: vi.fn(), toast: { add: vi.fn() }, route: { path: '/members' } }))
vi.mock('vue-router', () => ({ useRouter: () => ({ push }), useRoute: () => route }))
vi.mock('primevue/usetoast', () => ({ useToast: () => toast }))
vi.mock('@/stores/auth', () => ({ useAuthStore: () => ({ hasPerm: (name: string) => name !== 'orders.add_order', linkedPerson: null }) }))
vi.mock('@/stores/duties', () => ({ useDutiesStore: () => ({ duties: [] }) }))

const north = { id: 1, name: 'Jugend Nord', color: '#111111' }
const south = { id: 2, name: 'Jugend Süd', color: '#222222' }
function member(id: number, title: string, openIn: typeof south | null = null): SearchResult {
  return { kind: 'member', module: 'members', id, title, subtitle: '14 Jahre', icon: 'pi pi-user', to: `/members/${id}`, exact_code: false, departments: [openIn ?? north], open_in: openIn }
}
const kinds = [{ kind: 'item', module: 'inventory', label: 'Inventar' }, { kind: 'member', module: 'members', label: 'Mitglieder' }]
function answer(here: SearchResult[], elsewhere: SearchResult[] = []): { data: SearchResponse } {
  const groups = here.length ? [{ kind: 'member', label: 'Mitglieder', current_module: true, has_more: false, results: here }] : []
  return { data: { kinds, groups, other_departments: { has_more: false, results: elsewhere } } }
}

function resizeTo(width: number) {
  Object.defineProperty(window, 'innerWidth', { configurable: true, value: width })
}

describe('global search', () => {
  let wrapper: ReturnType<typeof mount>

  async function openSearch() {
    wrapper = mount(GlobalSearch, { global: { plugins: [PrimeVue], stubs: { transition: false } }, attachTo: document.body })
    useSearchStore().open()
    await flushPromises()
  }
  const field = () => document.querySelector<HTMLInputElement>('[role="combobox"]')!
  const dialogText = () => document.querySelector('.global-search')?.textContent ?? ''
  async function type(value: string) {
    field().value = value
    field().dispatchEvent(new Event('input'))
    await flushPromises()
  }
  async function press(key: string) {
    field().dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true }))
    await flushPromises()
  }
  async function wait(ms = 200) {
    await vi.advanceTimersByTimeAsync(ms)
    await flushPromises()
  }

  beforeEach(() => {
    vi.useFakeTimers()
    window.matchMedia ??= ((query: string) => ({ matches: false, media: query, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia
    Element.prototype.scrollIntoView = vi.fn()
    resizeTo(1366)
    setActivePinia(createPinia())
    sessionStorage.clear()
    localStorage.clear()
    vi.clearAllMocks()
    api.recent.mockResolvedValue({ data: { kinds, results: [] } })
    api.preview.mockResolvedValue({ data: { ...member(1, 'Lena Krüger'), label: 'Mitglieder', facts: [], actions: [] } })
    const departments = useDepartmentsStore()
    departments.departments = [north, south] as never
    departments.setActiveDepartment(1)
  })
  afterEach(() => {
    wrapper.unmount()
    vi.useRealTimers()
  })

  it('names the department being searched and offers only permitted actions', async () => {
    await openSearch()
    expect(dialogText()).toContain('Du suchst in: Jugend Nord')
    expect(dialogText()).toContain('Mitglied anlegen')
    expect(dialogText()).not.toContain('Bestellung anlegen')
  })

  it('asks once after typing, with page and department', async () => {
    api.search.mockResolvedValue(answer([member(1, 'Lena Krüger')]))
    await openSearch()
    await type('kr')
    await wait(50)
    await type('krü')
    await wait()
    expect(api.search).toHaveBeenCalledOnce()
    expect(api.search.mock.calls[0]![0]).toEqual({ query: 'krü', module: 'members', kind: '', department: 1 })
  })

  it('shows hits of other departments apart and switches there on opening', async () => {
    api.search.mockResolvedValue(answer([], [member(2, 'Jonas Krüger', south)]))
    await openSearch()
    await type('jonas')
    await wait()
    expect(dialogText()).toContain('Nichts gefunden in „Jugend Nord“.')
    expect(dialogText()).toContain('In anderen Abteilungen')
    await press('Enter')
    expect(useDepartmentsStore().activeDepartmentId).toBe(2)
    expect(push).toHaveBeenCalledWith('/members/2')
    expect(toast.add).toHaveBeenCalledWith(expect.objectContaining({ summary: 'Abteilung gewechselt' }))
    expect(useSearchStore().visible).toBe(false)
  })

  it('keeps the department for hits of the current one', async () => {
    api.search.mockResolvedValue(answer([member(1, 'Lena Krüger'), member(3, 'Mia Krüger')]))
    await openSearch()
    await type('krü')
    await wait()
    await press('ArrowDown')
    expect(field().getAttribute('aria-activedescendant')).toBe(document.querySelector('[aria-selected="true"]')?.id)
    await press('Enter')
    expect(push).toHaveBeenCalledWith('/members/3')
    expect(useDepartmentsStore().activeDepartmentId).toBe(1)
    expect(toast.add).not.toHaveBeenCalled()
  })

  it('Enter before the answer opens the new first hit, not an old row', async () => {
    api.search.mockResolvedValueOnce(answer([member(1, 'Lena Krüger')])).mockResolvedValueOnce(answer([member(4, 'Tom Graf')]))
    await openSearch()
    await type('lena')
    await wait()
    await type('graf')
    await press('Enter')
    expect(push).not.toHaveBeenCalled()
    await wait()
    expect(push).toHaveBeenCalledWith('/members/4')
  })

  it('finds pages without an answer from the server', async () => {
    api.search.mockReturnValue(new Promise(() => {}))
    await openSearch()
    await type('inventur')
    expect(dialogText()).toContain('Seite · Material')
  })

  it('reports errors and drops everything on closing', async () => {
    api.search.mockRejectedValueOnce({ response: { status: 429, data: { detail: 'Zu viele Anfragen.' } } })
    await openSearch()
    await type('lena')
    await wait()
    expect(dialogText()).toContain('Zu viele Anfragen.')
    api.search.mockResolvedValue(answer([member(1, 'Lena Krüger')]))
    await type('lena k')
    await wait()
    expect(useSearchStore().response).not.toBeNull()
    useSearchStore().close()
    await flushPromises()
    expect(useSearchStore().response).toBeNull()
  })

  it('offers preview and actions on small screens through an own button', async () => {
    resizeTo(390)
    api.search.mockResolvedValue(answer([member(1, 'Lena Krüger')]))
    await openSearch()
    await type('lena')
    await wait()
    expect(api.preview).not.toHaveBeenCalled()
    document.querySelector<HTMLButtonElement>('[aria-label="Vorschau und Aktionen: Lena Krüger"]')!.click()
    await flushPromises()
    expect(api.preview).toHaveBeenCalledOnce()
    expect(dialogText()).toContain('Zurück zu den Treffern')
  })
})
