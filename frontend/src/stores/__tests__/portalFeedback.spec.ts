import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { portalApi } from '@/api/portal'
import { usePortalFeedbackStore } from '../portalFeedback'

vi.mock('@/api/portal', () => ({ portalApi: { feedback: vi.fn() } }))

const entry = (id: number) => ({ id, date: '2026-10-16T18:00:00+02:00', type: 'Rückmeldung', service: null, text: '<p>x</p>', author: 'Jan', edited: false })

describe('portalFeedback store (issue #58)', () => {
  beforeEach(() => { setActivePinia(createPinia()); vi.clearAllMocks() })

  it('loads the entries of one person', async () => {
    vi.mocked(portalApi.feedback).mockResolvedValue({ data: { count: 1, next: null, previous: null, results: [entry(1)] } } as never)
    const store = usePortalFeedbackStore()
    await store.load(2)
    expect(portalApi.feedback).toHaveBeenCalledWith(2)
    expect(store.entries).toHaveLength(1)
  })

  it('drops the entries of the previous person before loading another one', async () => {
    const store = usePortalFeedbackStore()
    vi.mocked(portalApi.feedback).mockResolvedValueOnce({ data: { count: 1, next: null, previous: null, results: [entry(1)] } } as never)
    await store.load(2)
    vi.mocked(portalApi.feedback).mockRejectedValueOnce(new Error('offline'))
    await store.load(3)
    expect(store.entries).toEqual([])
    expect(store.error).toBeTruthy()
  })

  it('clears everything when the page closes', async () => {
    vi.mocked(portalApi.feedback).mockResolvedValue({ data: { count: 1, next: null, previous: null, results: [entry(1)] } } as never)
    const store = usePortalFeedbackStore()
    await store.load(2)
    store.clear()
    expect(store.entries).toEqual([])
    expect(store.personId).toBeNull()
  })
})
