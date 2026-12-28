import { beforeEach, afterEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import type { AxiosResponse, InternalAxiosRequestConfig } from 'axios'
import { operationsApi } from '@/api/operations'
import type { VehicleReport } from '@/types/operations'
import { dropAllDrafts, readDraft } from '@/utils/vehicleReportDrafts'
import { useVehicleReportStore } from '../vehicleReport'

vi.mock('@/api/operations')
vi.mock('@/stores/auth', () => ({ useAuthStore: () => ({ user: { id: 5 } }) }))

function response<T>(data: T): AxiosResponse<T> {
  return { data, status: 200, statusText: 'OK', headers: {}, config: { headers: {} } as InternalAxiosRequestConfig }
}
const failure = (status: number, data: unknown = {}) => ({ response: { status, data } })
const NETWORK = { code: 'ERR_NETWORK', message: 'Network Error' }

function report(extra: Partial<VehicleReport> = {}): VehicleReport {
  return {
    id: 1, kind: 'vehicle', status: 'draft', revision: 1, author_name: '', submitted_at: null, template_name: 'Allgemein', schema: { elements: [] }, answers: {}, text: '',
    problems: [], operation: { id: 3, keyword: 'B 3', alarm_at: '2026-12-23T17:42:00Z', place: '', locked: false },
    line: { id: 9, vehicle: 2, vehicle_ref: { id: 2, name: 'HLF 20', number: '', plate: '' }, departed_at: null, arrived_at: null, left_at: null, returned_at: null, kilometres: null, notes: '' },
    seats: [{ key: 'driver', label: 'Maschinist', row: 1, respiratory: false }], people: [], load: [], respiratory_assets: [], equipment: [], extra_equipment: [], missing: [], ...extra,
  }
}

describe('vehicle report store', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    localStorage.clear()
    setActivePinia(createPinia())
    vi.resetAllMocks()
    vi.mocked(operationsApi.vehicleReport).mockResolvedValue(response(report()))
    vi.mocked(operationsApi.crewCandidates).mockResolvedValue(response({ other_departments: false, licence: '', results: [{ id: 4, name: 'Mia Muster', department: 'Mitte', on_vehicle: '', may_drive: null, respiratory_ready: null }] }))
  })
  afterEach(() => vi.useRealTimers())

  it('sends only the changed parts together with the revision', async () => {
    const store = useVehicleReportStore()
    await store.open(3, 9)
    vi.mocked(operationsApi.saveVehicleReport).mockResolvedValue(response(report({ revision: 2, text: 'Hallo' })))
    store.change({ text: 'Hal' })
    store.change({ text: 'Hallo' })
    await vi.advanceTimersByTimeAsync(1000)
    expect(operationsApi.saveVehicleReport).toHaveBeenCalledTimes(1)
    expect(operationsApi.saveVehicleReport).toHaveBeenCalledWith(3, 9, { text: 'Hallo', revision: 1 })
    expect(store.state).toBe('saved')
    expect(readDraft(5, 9)).toBeNull()
  })

  it('keeps the change on the device without a network and sends it later', async () => {
    const store = useVehicleReportStore()
    await store.open(3, 9)
    vi.mocked(operationsApi.saveVehicleReport).mockRejectedValueOnce(NETWORK).mockResolvedValue(response(report({ revision: 2, equipment: [7] })))
    store.change({ equipment: [7] })
    await vi.advanceTimersByTimeAsync(1000)
    expect(store.state).toBe('offline')
    expect(readDraft(5, 9)?.parts).toEqual({ equipment: [7] })
    await vi.advanceTimersByTimeAsync(16_000)
    expect(store.state).toBe('saved')
    expect(readDraft(5, 9)).toBeNull()
  })

  it('drops seats from a restored draft that the seat plan no longer has', async () => {
    const first = useVehicleReportStore()
    await first.open(3, 9)
    vi.mocked(operationsApi.saveVehicleReport).mockRejectedValue(NETWORK)
    first.change({ crew: [{ seat: 'driver', member: 4 }, { seat: 'seat_1', member: 5 }] })
    await vi.advanceTimersByTimeAsync(1000)
    setActivePinia(createPinia())
    const second = useVehicleReportStore()
    await second.open(3, 9)
    expect(second.draft?.crew).toEqual([{ seat: 'driver', member: 4 }])
  })

  it('restores an unsent draft after a reload and stores no names', async () => {
    const first = useVehicleReportStore()
    await first.open(3, 9)
    vi.mocked(operationsApi.saveVehicleReport).mockRejectedValue(NETWORK)
    first.change({ crew: [{ seat: 'driver', member: 4 }] })
    await vi.advanceTimersByTimeAsync(1000)
    expect(JSON.stringify({ ...localStorage })).not.toContain('Mia')

    setActivePinia(createPinia())
    const second = useVehicleReportStore()
    await second.open(3, 9)
    expect(second.draft?.crew).toEqual([{ seat: 'driver', member: 4 }])
    expect(second.names.get(4)).toBe('Mia Muster')
  })

  it('stops on a conflict and lets the person decide', async () => {
    const store = useVehicleReportStore()
    await store.open(3, 9)
    vi.mocked(operationsApi.saveVehicleReport).mockRejectedValueOnce(failure(409, { detail: 'geändert' }))
    store.change({ text: 'meins' })
    await vi.advanceTimersByTimeAsync(1000)
    expect(store.state).toBe('conflict')
    store.change({ text: 'meins!' })
    await vi.advanceTimersByTimeAsync(20_000)
    expect(operationsApi.saveVehicleReport).toHaveBeenCalledTimes(1)

    vi.mocked(operationsApi.vehicleReport).mockResolvedValue(response(report({ revision: 6, text: 'anderes', equipment: [1] })))
    vi.mocked(operationsApi.saveVehicleReport).mockResolvedValue(response(report({ revision: 7, text: 'meins!', equipment: [1] })))
    await store.resolveConflict(true)
    expect(operationsApi.saveVehicleReport).toHaveBeenLastCalledWith(3, 9, { text: 'meins!', revision: 6 })
    expect(store.draft?.equipment).toEqual([1])
  })

  it('can take the version of the other device instead', async () => {
    const store = useVehicleReportStore()
    await store.open(3, 9)
    vi.mocked(operationsApi.saveVehicleReport).mockRejectedValueOnce(failure(409))
    store.change({ text: 'meins' })
    await vi.advanceTimersByTimeAsync(1000)
    vi.mocked(operationsApi.vehicleReport).mockResolvedValue(response(report({ revision: 6, text: 'anderes' })))
    await store.resolveConflict(false)
    expect(store.draft?.text).toBe('anderes')
    expect(store.state).toBe('saved')
    expect(readDraft(5, 9)).toBeNull()
  })

  it('holds back an undescribed problem but sends the rest', async () => {
    const store = useVehicleReportStore()
    await store.open(3, 9)
    vi.mocked(operationsApi.saveVehicleReport).mockResolvedValue(response(report({ revision: 2, text: 'ok' })))
    store.change({ problems: [{ asset: null, missing: false, text: '' }], text: 'ok' })
    await vi.advanceTimersByTimeAsync(1000)
    expect(operationsApi.saveVehicleReport).toHaveBeenCalledWith(3, 9, { text: 'ok', revision: 1 })
    expect(store.draft?.problems).toHaveLength(1)
  })

  it('does not submit while something is unsaved, and submits after saving', async () => {
    const store = useVehicleReportStore()
    await store.open(3, 9)
    vi.mocked(operationsApi.saveVehicleReport).mockRejectedValueOnce(NETWORK).mockResolvedValue(response(report({ revision: 2, text: 'x' })))
    vi.mocked(operationsApi.submitVehicleReport).mockResolvedValue(response({ status: 'submitted' as const, revision: 3, submitted_at: '2026-12-23T20:00:00Z' }))
    store.change({ text: 'x' })
    expect(await store.submit()).toBe(false)
    expect(operationsApi.submitVehicleReport).not.toHaveBeenCalled()
    expect(await store.submit()).toBe(true)
    expect(store.report?.status).toBe('submitted')
    expect(store.report?.revision).toBe(3)
  })

  it('needs a reason once the operation is closed', async () => {
    vi.mocked(operationsApi.vehicleReport).mockResolvedValue(response(report({ operation: { id: 3, keyword: '', alarm_at: '2026-12-23T17:42:00Z', place: '', locked: true } })))
    const store = useVehicleReportStore()
    await store.open(3, 9)
    store.change({ text: 'x' })
    expect(await store.save()).toBe(false)
    expect(operationsApi.saveVehicleReport).not.toHaveBeenCalled()
    store.reason = 'Zeit berichtigt'
    vi.mocked(operationsApi.saveVehicleReport).mockResolvedValue(response(report({ revision: 2, text: 'x' })))
    expect(await store.save()).toBe(true)
    expect(operationsApi.saveVehicleReport).toHaveBeenCalledWith(3, 9, { text: 'x', revision: 1, reason: 'Zeit berichtigt' })
  })

  it('removes every draft on logout', async () => {
    const store = useVehicleReportStore()
    await store.open(3, 9)
    store.change({ text: 'x' })
    expect(readDraft(5, 9)).not.toBeNull()
    dropAllDrafts()
    expect(readDraft(5, 9)).toBeNull()
  })
})
