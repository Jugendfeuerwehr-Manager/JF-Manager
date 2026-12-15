import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { useAdmissionsStore } from '../admissions'
import { useAdmissionFormsStore } from '../admissionForms'
import { admissionTextBlocksApi, applicationsApi } from '@/api/admissions'
import type { AdmissionTextBlock, ApplicationListItem } from '@/types/admissions'

vi.mock('@/api/admissions', () => ({
  admissionFormsApi: {},
  admissionVouchersApi: {},
  meetingsApi: {},
  applicationsApi: { list: vi.fn(), remove: vi.fn(), deletionImpact: vi.fn() },
  admissionTextBlocksApi: { list: vi.fn(), create: vi.fn(), update: vi.fn(), remove: vi.fn(), deletionImpact: vi.fn() }
}))

const application = (id: number) => ({ id, applicant_name: `A${id}` }) as ApplicationListItem
const block = (id: number, title: string): AdmissionTextBlock => ({ id, department: 1, title, body: '<p>x</p>', can_edit: true, updated_at: '' })

describe('deleting applications and text blocks', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  it('drops a deleted application from the list and the open detail', async () => {
    const store = useAdmissionsStore()
    vi.mocked(applicationsApi.list).mockResolvedValue({ data: { count: 2, results: [application(1), application(2)] } } as never)
    await store.fetchApplications()
    store.current = { id: 1 } as never
    vi.mocked(applicationsApi.remove).mockResolvedValue({} as never)
    await store.deleteApplication(1)
    expect(applicationsApi.remove).toHaveBeenCalledWith(1)
    expect(store.applications.map((item) => item.id)).toEqual([2])
    expect(store.current).toBeNull()
  })

  it('keeps the application and reports when deleting is refused', async () => {
    const store = useAdmissionsStore()
    vi.mocked(applicationsApi.remove).mockRejectedValue({ isAxiosError: true, response: { status: 403, data: { detail: 'Keine Berechtigung' } } })
    await expect(store.deleteApplication(1)).rejects.toBeTruthy()
    expect(store.error).toBeTruthy()
  })

  it('creates sorted, updates and deletes text blocks', async () => {
    const store = useAdmissionFormsStore()
    vi.mocked(admissionTextBlocksApi.list).mockResolvedValue({ data: { count: 1, results: [block(1, 'Zeugnis')] } } as never)
    await store.fetchTextBlocks()
    vi.mocked(admissionTextBlocksApi.create).mockResolvedValue({ data: block(2, 'Passbild') } as never)
    await store.saveTextBlock({ title: 'Passbild', body: '<p>x</p>', department: 1 })
    expect(store.textBlocks.map((item) => item.title)).toEqual(['Passbild', 'Zeugnis'])
    vi.mocked(admissionTextBlocksApi.update).mockResolvedValue({ data: block(1, 'Zeugnisse') } as never)
    await store.saveTextBlock({ title: 'Zeugnisse', body: '<p>x</p>', department: 1 }, 1)
    expect(admissionTextBlocksApi.update).toHaveBeenCalledWith(1, { title: 'Zeugnisse', body: '<p>x</p>' })
    vi.mocked(admissionTextBlocksApi.remove).mockResolvedValue({} as never)
    await store.deleteTextBlock(2)
    expect(store.textBlocks.map((item) => item.title)).toEqual(['Zeugnisse'])
  })
})
