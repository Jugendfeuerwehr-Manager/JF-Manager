import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import type { AxiosResponse, InternalAxiosRequestConfig } from 'axios'
import { positionKey, useStocktakingStore } from '../stocktaking'
import { stocktakingApi } from '@/api/stocktaking'
import { locationsApi } from '@/api/inventory'
import type { PaginatedResponse } from '@/types/api'
import type { StorageLocation } from '@/types/inventory'
import type { RecordedLine, StockCountDetail } from '@/types/stocktaking'

vi.mock('@/api/stocktaking')
vi.mock('@/api/inventory')

function response<T>(data: T): AxiosResponse<T> {
  return { data, status: 200, statusText: 'OK', headers: {}, config: { headers: {} } as InternalAxiosRequestConfig }
}

const detail: StockCountDetail = {
  id: 7,
  title: 'Dezember',
  department: 1,
  department_name: 'JF',
  status: 'open',
  blind: true,
  note: '',
  created_at: '2026-12-01T10:00:00Z',
  created_by_name: 'Kleiderwart',
  closed_at: null,
  closed_by_name: null,
  summary: { positions: 2, counted: 0, deviations: 0, recount: 0, locations: 1 },
  areas: [],
  can_count: true,
  can_book: false,
  can_delete: false,
  single_location: true,
}

function line(counted: number): RecordedLine {
  return { id: 1, location: 3, item: null, item_variant: 9, counted, counted_at: null, review_status: 'open', resolution: '' }
}

describe('stocktaking store', () => {
  beforeEach(() => {
    localStorage.clear()
    setActivePinia(createPinia())
    vi.clearAllMocks()
    vi.mocked(stocktakingApi.get).mockResolvedValue(response(detail))
  })

  it('uses the backend identity for positions', () => {
    expect(positionKey(3, 5, 9)).toBe('3-0-9')
    expect(positionKey(3, 5, null)).toBe('3-5-0')
  })

  it('shows a step at once and adopts the server value', async () => {
    let finish: (value: AxiosResponse<RecordedLine>) => void = () => {}
    vi.mocked(stocktakingApi.record).mockReturnValue(new Promise(resolve => { finish = resolve }))
    const store = useStocktakingStore()
    await store.loadCount(7)

    store.step({ location: 3, item_variant: 9, delta: 1 })
    store.step({ location: 3, item_variant: 9, delta: 1 })
    expect(store.countedFor('3-0-9')).toBe(2)

    finish(response(line(1)))
    await vi.waitFor(() => expect(stocktakingApi.record).toHaveBeenCalledTimes(2))
  })

  it('keeps steps on the device while offline and sends them with their key later', async () => {
    vi.mocked(stocktakingApi.record).mockRejectedValueOnce(new Error('Network Error'))
    const store = useStocktakingStore()
    await store.loadCount(7)

    store.step({ location: 3, item_variant: 9, quantity: 5 })
    await vi.waitFor(() => expect(store.offline).toBe(true))
    expect(store.pendingSteps).toBe(1)
    expect(store.countedFor('3-0-9')).toBe(5)
    const saved = JSON.parse(localStorage.getItem('jf-stocktaking-queue-7') ?? '[]')
    expect(saved).toHaveLength(1)

    vi.mocked(stocktakingApi.record).mockResolvedValue(response(line(5)))
    await store.flush()
    expect(store.pendingSteps).toBe(0)
    const [, sent] = vi.mocked(stocktakingApi.record).mock.calls.at(-1)!
    expect(sent.key).toBe(saved[0].key)
  })

  it('drops a rejected step and reports it', async () => {
    vi.mocked(stocktakingApi.record).mockRejectedValue({ response: { status: 400, data: { detail: 'Diese Inventur ist abgeschlossen.' } } })
    const store = useStocktakingStore()
    await store.loadCount(7)

    store.step({ location: 3, item_variant: 9, delta: 1 })
    await vi.waitFor(() => expect(store.error).toBe('Diese Inventur ist abgeschlossen.'))
    expect(store.pendingSteps).toBe(0)
  })

  it('refuses to complete an area while steps are still pending', async () => {
    vi.mocked(stocktakingApi.record).mockRejectedValue(new Error('Network Error'))
    const store = useStocktakingStore()
    await store.loadCount(7)
    store.step({ location: 3, item_variant: 9, delta: 1 })

    expect(await store.completeArea(4)).toBe(false)
    expect(stocktakingApi.completeArea).not.toHaveBeenCalled()
  })

  it('offers own, central and shared locations for a count, never foreign or personal ones', async () => {
    const location = (id: number, department: number | null, extra: Partial<StorageLocation> = {}): StorageLocation => ({
      id, name: `Ort ${id}`, parent: null, parent_name: null, is_member: false, member: null,
      department, shared_with: [], shared_with_names: [], full_path: `Ort ${id}`, ...extra,
    })
    const rows = [
      location(1, 1),
      location(2, null),
      location(3, 2, { shared_with: [1] }),
      location(4, 2),
      location(5, 1, { is_member: true, member: 8 }),
    ]
    const page: PaginatedResponse<StorageLocation> = { count: rows.length, next: null, previous: null, results: rows }
    vi.mocked(locationsApi.list).mockResolvedValue(response(page))
    const store = useStocktakingStore()

    await store.loadLocations(1)

    expect(store.locations.map(l => l.id)).toEqual([1, 2, 3])
    expect(vi.mocked(locationsApi.list).mock.calls.at(-1)?.[0]).toMatchObject({ department: 1, is_member: false })
  })
})
