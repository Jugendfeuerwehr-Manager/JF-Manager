import { describe, expect, it, vi } from 'vitest'
import { collectAllPages } from '../allPages'

function pagedApi(total: number) {
  const rows = Array.from({ length: total }, (_, id) => ({ id }))
  return vi.fn(async (params: { limit?: number; offset?: number }) => {
    const offset = params.offset ?? 0
    const limit = params.limit ?? 100
    return { data: { count: total, next: null, previous: null, results: rows.slice(offset, offset + limit) } }
  })
}

describe('collectAllPages', () => {
  it('loads every page instead of stopping at the first', async () => {
    const api = pagedApi(132)
    const result = await collectAllPages(api, {}, 50)
    expect(result.results).toHaveLength(132)
    expect(result.count).toBe(132)
    expect(api).toHaveBeenCalledTimes(3)
  })

  it('keeps filters and an explicit page size', async () => {
    const api = pagedApi(10)
    await collectAllPages(api, { limit: 4, location: 2 } as { limit: number; location: number })
    expect(api).toHaveBeenCalledWith({ limit: 4, offset: 0, location: 2 })
    expect(api).toHaveBeenCalledWith({ limit: 4, offset: 8, location: 2 })
  })

  it('passes an explicit page request through unchanged', async () => {
    const api = pagedApi(300)
    const result = await collectAllPages(api, { limit: 20, offset: 40 })
    expect(result.results).toHaveLength(20)
    expect(api).toHaveBeenCalledTimes(1)
  })

  it('stops when the server returns an empty page', async () => {
    const api = vi.fn(async () => ({ data: { count: 5, next: null, previous: null, results: [] as { id: number }[] } }))
    const result = await collectAllPages(api)
    expect(result.results).toHaveLength(0)
    expect(api).toHaveBeenCalledTimes(2)
  })
})
