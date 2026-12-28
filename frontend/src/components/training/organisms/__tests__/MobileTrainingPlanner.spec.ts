import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, shallowMount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import MobileTrainingPlanner from '../MobileTrainingPlanner.vue'
import TrainingSessionHeader from '../TrainingSessionHeader.vue'

const mocks = vi.hoisted(() => ({ plan: vi.fn(), news: vi.fn(), push: vi.fn() }))
vi.mock('@/api/training', () => ({ trainingSessionsApi: { plan: mocks.plan } }))
vi.mock('@/api/participation', () => ({ participationApi: { newResponses: mocks.news } }))
vi.mock('vue-router', () => ({ useRouter: () => ({ push: mocks.push }) }))
vi.mock('@/stores/auth', () => ({ useAuthStore: () => ({ hasPerm: () => false }) }))

describe('MobileTrainingPlanner', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.resetAllMocks()
    mocks.news.mockResolvedValue({ data: { sessions: { 4: 2 } } })
    mocks.plan.mockResolvedValue({ data: {
      id: 4, revision: 1, title: 'Zeltlager', date: '2030-01-01', start_time: '18:00:00', end_time: '20:00:00', status: 'published',
      description: '', location: '', notes: '', department: 1, groups: [], recurrence_rule: null, can_manage_plan: true, blocks: [],
      linked_service_id: null, linked_service_start: null, requires_service_confirmation: false,
    } })
  })

  it('shares its header with the participants and returns to the calendar after deleting', async () => {
    const wrapper = shallowMount(MobileTrainingPlanner, { props: { sessionId: 4 } })
    await flushPromises()
    expect(mocks.news).toHaveBeenCalledWith([4])
    const header = wrapper.findComponent(TrainingSessionHeader)
    expect(header.props()).toMatchObject({ sessionId: 4, view: 'plan', session: { title: 'Zeltlager' } })
    header.vm.$emit('deleted')
    expect(mocks.push).toHaveBeenCalledWith('/training')
  })
})
