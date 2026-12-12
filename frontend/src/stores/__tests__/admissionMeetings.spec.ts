import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { useAdmissionsStore } from '../admissions'
import { applicationsApi, meetingsApi } from '@/api/admissions'
import type { CommitteeMeeting } from '@/types/admissions'

vi.mock('@/api/admissions', () => ({
  admissionVouchersApi: {},
  applicationsApi: { list: vi.fn() },
  meetingsApi: { list: vi.fn(), create: vi.fn(), update: vi.fn(), remove: vi.fn(), deletionImpact: vi.fn(), decide: vi.fn() }
}))

const meeting = (id: number, overrides: Partial<CommitteeMeeting> = {}): CommitteeMeeting => ({
  id, department: 1, body: 'Jugendausschuss', date: '2026-12-01', protocol_ref: '', note: '', decision_count: 0, can_edit: true, created_at: '', ...overrides
})

describe('admissions store: meetings', () => {
  beforeEach(async () => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    vi.mocked(meetingsApi.list).mockResolvedValue({ data: { count: 2, results: [meeting(1), meeting(2)] } } as never)
    await useAdmissionsStore().fetchMeetings()
  })

  it('replaces the edited meeting in the list', async () => {
    const store = useAdmissionsStore()
    vi.mocked(meetingsApi.update).mockResolvedValue({ data: meeting(2, { body: 'Vorstand' }) } as never)
    await store.updateMeeting(2, { body: 'Vorstand' })
    expect(meetingsApi.update).toHaveBeenCalledWith(2, { body: 'Vorstand' })
    expect(store.meetings.map((item) => item.body)).toEqual(['Jugendausschuss', 'Vorstand'])
  })

  it('drops a deleted meeting and reloads the applications it reopened', async () => {
    const store = useAdmissionsStore()
    vi.mocked(meetingsApi.remove).mockResolvedValue({} as never)
    vi.mocked(applicationsApi.list).mockResolvedValue({ data: { count: 0, results: [] } } as never)
    await store.deleteMeeting(1)
    expect(store.meetings.map((item) => item.id)).toEqual([2])
    expect(applicationsApi.list).toHaveBeenCalled()
  })

  it('keeps the meeting and reports the reason when deleting is refused', async () => {
    const store = useAdmissionsStore()
    vi.mocked(meetingsApi.remove).mockRejectedValue({
      isAxiosError: true,
      response: { status: 400, data: { detail: 'Die Sitzung kann nicht gelöscht werden.' } }
    })
    await expect(store.deleteMeeting(1)).rejects.toBeTruthy()
    expect(store.meetings).toHaveLength(2)
    expect(store.error).toBeTruthy()
  })
})
