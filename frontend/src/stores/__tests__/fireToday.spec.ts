import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { useFireTodayStore } from '../fireToday'

const on = vi.hoisted(() => ({ modules: [] as string[], rights: null as string[] | null }))
const api = vi.hoisted(() => ({
  overview: vi.fn(), packages: vi.fn(), readiness: vi.fn(), submissions: vi.fn(), accidents: vi.fn(), services: vi.fn(), operations: vi.fn(),
}))
vi.mock('@/composables/useClientConfiguration', () => ({ moduleEnabled: (key: string) => on.modules.includes(key) }))
vi.mock('@/stores/auth', () => ({ useAuthStore: () => ({ hasPerm: (perm: string) => !on.rights || on.rights.includes(perm) }) }))
vi.mock('@/api/equipment', () => ({ equipmentApi: { overview: api.overview, packages: api.packages } }))
vi.mock('@/api/readiness', () => ({ readinessApi: { overview: api.readiness, submissions: api.submissions } }))
vi.mock('@/api/accidents', () => ({ accidentsApi: { list: api.accidents } }))
vi.mock('@/api/servicebook', () => ({ servicebookApi: { services: { list: api.services } } }))
vi.mock('@/api/operations', () => ({ operationsApi: { list: api.operations }, formatTime: String }))

const iso = (days: number) => new Date(Date.now() + days * 86_400_000).toISOString().slice(0, 10)

describe('fireToday', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    on.modules = ['equipment', 'readiness', 'accidents']
    on.rights = null
    api.overview.mockResolvedValue({ data: { can_see_dues: true, todos: [{ key: 'overdue', count: 0 }, { key: '7', count: 0 }, { key: 'after_use', count: 9 }, { key: 'broken', count: 2 }] } })
    api.packages.mockResolvedValue({ data: { today: iso(0), packages: [
      { key: 'a', planned_for: iso(3), title: 'Leiterprüfung', orders: [1, 2] },
      { key: 'b', planned_for: iso(60), title: 'Später', orders: [1] },
      { key: 'c', planned_for: null, title: 'Ohne Termin', orders: [1] },
    ] } })
    api.readiness.mockResolvedValue({ data: { functions: [{ name: 'Atemschutz', needed: 8, available: 5 }, { name: 'Maschinist', needed: 2, available: 4 }] } })
    api.submissions.mockResolvedValue({ data: { count: 1 } })
    api.accidents.mockResolvedValue({ data: { count: 0 } })
    api.services.mockResolvedValue({ data: { results: [{ id: 4, start: `${iso(1)}T19:30:00+01:00`, topic: 'Löschangriff', place: 'Hof' }] } })
  })

  it('names what is to do and merges the dates in order', async () => {
    const store = useFireTodayStore()
    await store.load()
    expect(store.afterUse).toBe(9)
    expect(store.tiles.map((tile) => tile.key)).toEqual(['equipment', 'readiness', 'submissions'])
    expect(store.tiles[0]).toMatchObject({ value: 2, label: 'defekt' })
    expect(store.tiles[1]!.hint).toBe('Atemschutz 5 von 8')
    expect(store.dates.map((entry) => entry.title)).toEqual(['Löschangriff', 'Leiterprüfung'])
  })

  it('asks nothing for switched-off modules or missing rights', async () => {
    on.modules = []
    await useFireTodayStore().load()
    on.modules = ['equipment', 'readiness', 'accidents']
    on.rights = []
    await useFireTodayStore().load()
    for (const call of Object.values(api)) expect(call).not.toHaveBeenCalled()
  })

  it('drops late answers of an earlier run, e.g. after a change of department', async () => {
    let answerLate = (_value: unknown) => {}
    api.services.mockReturnValueOnce(new Promise((resolve) => { answerLate = resolve }))
    api.accidents.mockResolvedValueOnce({ data: { count: 3 } })
    const store = useFireTodayStore()
    const first = store.load()
    await store.load()
    answerLate({ data: { results: [{ id: 9, start: `${iso(1)}T18:00:00+01:00`, topic: 'Andere Abteilung', place: '' }] } })
    await first
    expect(store.dates.map((entry) => entry.title)).toEqual(['Löschangriff', 'Leiterprüfung'])
    expect(store.tiles.map((tile) => tile.key)).toEqual(['equipment', 'readiness', 'submissions'])
  })

  it('keeps the rest when one source fails', async () => {
    api.readiness.mockRejectedValue(new Error('offline'))
    const store = useFireTodayStore()
    await store.load()
    expect(store.tiles.map((tile) => tile.key)).toEqual(['equipment', 'submissions'])
  })
})
