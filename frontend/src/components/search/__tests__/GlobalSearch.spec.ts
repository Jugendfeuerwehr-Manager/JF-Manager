import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import GlobalSearch from '../organisms/GlobalSearch.vue'
import { useClientConfiguration } from '@/composables/useClientConfiguration'
import { useDepartmentsStore } from '@/stores/departments'
import { useSearchStore } from '@/stores/search'
import type { SearchResponse, SearchResult } from '@/types/search'

const api = vi.hoisted(() => ({ search: vi.fn(), preview: vi.fn(), recent: vi.fn(), byCode: vi.fn() }))
vi.mock('@/api/search', () => ({ searchApi: api }))
vi.mock('@/api', () => ({ default: {}, onSessionProblem: vi.fn() }))
const { push, afterEachHooks, toast, route } = vi.hoisted(() => ({ push: vi.fn(), afterEachHooks: new Set<(to?: unknown, from?: unknown, failure?: unknown) => void>(), toast: { add: vi.fn() }, route: { path: '/members', query: {} as Record<string, string> } }))
vi.mock('vue-router', () => ({
  useRouter: () => ({ push, afterEach: (hook: () => void) => { afterEachHooks.add(hook); return () => afterEachHooks.delete(hook) } }),
  useRoute: () => route,
  isNavigationFailure: (failure: { type: number }, type: number) => failure.type === type,
  NavigationFailureType: { aborted: 4, duplicated: 16 },
}))
const arrive = (failure?: { type: number }) => [...afterEachHooks].forEach(hook => hook({}, {}, failure))
const camera = vi.hoisted(() => ({ read: (code: string) => { void code } }))
vi.mock('@/composables/useBarcodeScanner', async () => {
  const { ref } = await import('vue')
  return {
    hasCamera: () => true,
    useBarcodeScanner: (_video: unknown, onCode: (code: string) => void) => {
      camera.read = onCode
      return { supported: ref(true), active: ref(true), error: ref(null), start: vi.fn(), stop: vi.fn() }
    },
  }
})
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
    afterEachHooks.clear()
    Object.assign(route, { path: '/members', query: {} })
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
    expect(push).toHaveBeenCalledWith('/members/2')
    // The page being left must not reload in the other department.
    expect(useDepartmentsStore().activeDepartmentId).toBe(1)
    arrive()
    expect(useDepartmentsStore().activeDepartmentId).toBe(2)
    expect(toast.add).toHaveBeenCalledWith(expect.objectContaining({ summary: 'Abteilung gewechselt' }))
    expect(useSearchStore().visible).toBe(false)
  })

  it('stays in the department if the page is not left', async () => {
    api.search.mockResolvedValue(answer([], [member(2, 'Jonas Krüger', south)]))
    await openSearch()
    await type('jonas')
    await wait()
    await press('Enter')
    arrive({ type: 4 })
    arrive()
    expect(useDepartmentsStore().activeDepartmentId).toBe(1)
    expect(toast.add).not.toHaveBeenCalled()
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

  describe('scanning', () => {
    const jacket = { ...member(9, 'Einsatzjacke'), kind: 'item', module: 'inventory', to: '/inventory?tab=items&item=9', exact_code: true }

    function scanByHand(code: string) {
      for (const key of [...code, 'Enter']) {
        document.body.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true }))
      }
      return flushPromises()
    }
    async function mountClosed() {
      wrapper = mount(GlobalSearch, { global: { plugins: [PrimeVue], stubs: { transition: false } }, attachTo: document.body })
      await flushPromises()
    }
    async function scanWithCamera(code: string) {
      await openSearch()
      document.querySelector<HTMLButtonElement>('[aria-label="Code mit der Kamera scannen"]')!.click()
      await flushPromises()
      expect(dialogText()).toContain('Code scannen')
      camera.read(code)
      await flushPromises()
    }

    it('opens the only record with the code', async () => {
      api.byCode.mockResolvedValue({ data: { results: [{ ...jacket, open_in: south }] } })
      await scanWithCamera('JF-2041')
      expect(api.byCode).toHaveBeenCalledWith('JF-2041', 1)
      expect(push).toHaveBeenCalledWith(jacket.to)
      arrive()
      expect(toast.add).toHaveBeenCalledWith(expect.objectContaining({ summary: 'Abteilung gewechselt' }))
      expect(useSearchStore().visible).toBe(false)
    })

    it('shows an unknown code in the window', async () => {
      api.byCode.mockResolvedValue({ data: { results: [] } })
      api.search.mockResolvedValue(answer([]))
      await scanWithCamera('99999')
      await wait()
      expect(push).not.toHaveBeenCalled()
      expect(field().value).toBe('99999')
      expect(dialogText()).toContain('Kein Eintrag, den du sehen darfst, hat den Code „99999“.')
    })

    it('ignores the answer once the window is closed', async () => {
      let resolve = (value: unknown) => { void value }
      api.byCode.mockReturnValue(new Promise(done => { resolve = done }))
      await scanWithCamera('JF-2041')
      useSearchStore().close()
      await flushPromises()
      resolve({ data: { results: [jacket] } })
      await flushPromises()
      expect(push).not.toHaveBeenCalled()
      expect(useSearchStore().visible).toBe(false)
    })

    it('opens a hand scan from any page without the window', async () => {
      api.byCode.mockResolvedValue({ data: { results: [jacket] } })
      await mountClosed()
      await scanByHand('JF-2041')
      expect(push).toHaveBeenCalledWith(jacket.to)
      expect(useSearchStore().visible).toBe(false)
    })

    it('lets the user choose between several records', async () => {
      const twin = { ...jacket, id: 10, title: 'Einsatzhose', to: '/inventory?tab=items&item=10' }
      api.byCode.mockResolvedValue({ data: { results: [jacket, twin] } })
      api.search.mockResolvedValue(answer([jacket, twin]))
      await mountClosed()
      await scanByHand('JF-2041')
      await wait()
      expect(push).not.toHaveBeenCalled()
      expect(field().value).toBe('JF-2041')
      expect(dialogText()).toContain('Einsatzhose')
    })

    it.each([['/members/1/edit', {}], ['/inventory/lending', {}], ['/unfallmeldungen/neu', {}], ['/einsaetze/4/fahrzeuge/2', {}]])('does not leave a page with input: %s', async (path, query) => {
      Object.assign(route, { path, query })
      api.byCode.mockResolvedValue({ data: { results: [jacket] } })
      api.search.mockResolvedValue(answer([jacket]))
      await mountClosed()
      await scanByHand('JF-2041')
      await wait()
      expect(push).not.toHaveBeenCalled()
      expect(dialogText()).toContain('Einsatzjacke')
    })

    it('hands a scanned piece of equipment to the page made for it', async () => {
      const mask = { ...jacket, kind: 'asset', module: 'equipment', to: '/geraete/bestand?asset=9' }
      api.byCode.mockResolvedValue({ data: { results: [mask] } })
      const { modules } = useClientConfiguration()
      modules.equipment = true
      await mountClosed()
      await scanByHand('GAS-0004')
      modules.equipment = false
      expect(push).toHaveBeenCalledWith({ name: 'equipment-find', query: { code: 'GAS-0004' } })
    })

    it('leaves stocktaking its own scanner', async () => {
      route.path = '/inventur/3/zaehlplatz'
      await mountClosed()
      await scanByHand('JF-2041')
      expect(api.byCode).not.toHaveBeenCalled()
    })
  })
})
