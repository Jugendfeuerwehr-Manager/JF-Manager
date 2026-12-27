import { effectScope, ref } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { MAX_AGE_MS, cachedLoader, clearResponseCache } from '../responseCache'

interface Row { id: number; name: string }

/** A request whose answers the test hands out one by one. */
function manualRequest() {
  const calls: { params: unknown; resolve: (rows: Row[]) => void; reject: (error: unknown) => void }[] = []
  const request = vi.fn((params?: unknown) => new Promise<{ data: Row[] }>((resolve, reject) => {
    calls.push({ params, resolve: (rows) => resolve({ data: rows }), reject })
  }))
  return { calls, request }
}
const settle = () => new Promise((resolve) => setTimeout(resolve))
const refused = (status: number) => ({ response: { status, data: { detail: `Fehler ${status}` } } })

function setup() {
  const { calls, request } = manualRequest()
  const rows = ref<Row[]>([])
  const loading = ref(false)
  const error = ref<string | null>(null)
  const apply = vi.fn((data: Row[]) => { rows.value = data })
  const refreshFailed = vi.fn()
  const load = cachedLoader<Row[], object | void>({ name: 'rows', request, apply, loading, error, message: 'Nicht geladen', refreshFailed })
  return { calls, request, rows, loading, error, apply, load, refreshFailed }
}
const ANNA = { id: 1, name: 'Anna' }
const BEN = { id: 2, name: 'Ben' }

describe('cachedLoader', () => {
  beforeEach(() => localStorage.clear())
  afterEach(() => vi.useRealTimers())

  it('shows the kept answer at once and only takes over a different new one', async () => {
    const { calls, rows, loading, apply, load } = setup()
    const first = load({ page: 1 })
    expect(loading.value).toBe(true)
    calls[0]!.resolve([ANNA])
    await first
    expect(loading.value).toBe(false)

    rows.value = []
    await load({ page: 1 })
    expect(rows.value).toEqual([ANNA])
    expect(loading.value).toBe(false)
    calls[1]!.resolve([ANNA])
    await settle()
    expect(apply).toHaveBeenCalledTimes(2)

    await load({ page: 1 })
    calls[2]!.resolve([ANNA, BEN])
    await settle()
    expect(rows.value).toEqual([ANNA, BEN])
  })

  it('keeps answers apart by parameters and department', async () => {
    const { calls, loading, load } = setup()
    const first = load({ page: 1, search: undefined })
    calls[0]!.resolve([ANNA])
    await first

    void load({ page: 2 })
    expect(loading.value).toBe(true)
    localStorage.setItem('activeDepartmentId', '7')
    void load({ page: 1 })
    expect(loading.value).toBe(true)
    localStorage.removeItem('activeDepartmentId')
    void load({ page: 1 })
    expect(loading.value).toBe(false)
  })

  it('is not changed by a store that edits its rows', async () => {
    const { calls, rows, load } = setup()
    const first = load()
    calls[0]!.resolve([{ ...ANNA }])
    await first
    rows.value[0]!.name = 'Geändert'
    await load()
    expect(rows.value).toEqual([ANNA])
  })

  it('forgets everything after a write', async () => {
    const { calls, loading, load } = setup()
    const first = load()
    calls[0]!.resolve([ANNA])
    await first
    clearResponseCache()
    void load()
    expect(loading.value).toBe(true)
  })

  it('asks again when something was saved during the background request', async () => {
    const { calls, rows, load } = setup()
    const first = load()
    calls[0]!.resolve([ANNA])
    await first

    await load()
    rows.value = [] // deleted on the page …
    clearResponseCache() // … and saved
    calls[1]!.resolve([ANNA, BEN]) // asked before the deletion
    await settle()
    expect(rows.value).toEqual([])
    calls[2]!.resolve([BEN])
    await settle()
    expect(rows.value).toEqual([BEN])
  })

  it('never lets an older request replace the current one', async () => {
    const { calls, rows, load } = setup()
    const first = load({ search: 'a' })
    const second = load({ search: 'ab' })
    calls[1]!.resolve([BEN])
    await second
    calls[0]!.resolve([ANNA])
    await first
    expect(rows.value).toEqual([BEN])
  })

  it('reports a lost right in the background, but keeps the page without a connection', async () => {
    const { calls, rows, error, load, refreshFailed, loading } = setup()
    const first = load()
    calls[0]!.resolve([ANNA])
    await first

    await load()
    calls[1]!.reject(new Error('Network Error'))
    await settle()
    expect(error.value).toBeNull()
    expect(rows.value).toEqual([ANNA])
    expect(refreshFailed).not.toHaveBeenCalled()

    const again = load()
    calls[2]!.resolve([ANNA])
    await again
    await load()
    calls[3]!.reject(refused(403))
    await settle()
    expect(error.value).toBe('Fehler 403')
    expect(refreshFailed).toHaveBeenCalledOnce()
    // The refused answer is not shown again.
    void load()
    expect(loading.value).toBe(true)
  })

  it('passes on the error of a first request', async () => {
    const { calls, error, loading, load } = setup()
    const first = load()
    calls[0]!.reject(refused(500))
    await expect(first).rejects.toBeTruthy()
    expect(error.value).toBe('Fehler 500')
    expect(loading.value).toBe(false)
  })

  it('shares a running request and fills the cache ahead of time', async () => {
    const { calls, request, rows, load } = setup()
    load.prefetch({ page: 1 })
    expect(rows.value).toEqual([])
    const opened = load({ page: 1 })
    expect(request).toHaveBeenCalledOnce()
    calls[0]!.resolve([ANNA])
    await opened
    expect(rows.value).toEqual([ANNA])
  })

  it('does not show answers older than the limit', async () => {
    vi.useFakeTimers()
    const { calls, loading, load } = setup()
    const first = load()
    calls[0]!.resolve([ANNA])
    await first
    vi.advanceTimersByTime(MAX_AGE_MS + 1)
    void load()
    expect(loading.value).toBe(true)
  })

  it('does nothing for a page that is already closed', async () => {
    const scope = effectScope()
    const { calls, apply, load, refreshFailed } = scope.run(setup)!
    const first = load()
    calls[0]!.resolve([ANNA])
    await first
    await load()
    scope.stop()
    calls[1]!.reject(refused(404))
    await settle()
    expect(refreshFailed).not.toHaveBeenCalled()
    expect(apply).toHaveBeenCalledTimes(2)
  })
})
