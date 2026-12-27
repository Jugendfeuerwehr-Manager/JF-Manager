import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, shallowMount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ActionSheet, { type SheetAction } from '@/components/common/ActionSheet.vue'
import { useParticipationStore } from '@/stores/participation'
import type { TrainingSessionDetail } from '@/types/training'
import TrainingViewSwitch from '../../molecules/TrainingViewSwitch.vue'
import TrainingSessionHeader from '../TrainingSessionHeader.vue'

const mocks = vi.hoisted(() => ({ push: vi.fn(), replace: vi.fn(), confirm: vi.fn(), deleteSession: vi.fn(), query: {} as Record<string, string> }))
vi.mock('vue-router', () => ({ useRouter: () => ({ push: mocks.push, replace: mocks.replace }), useRoute: () => ({ query: mocks.query }) }))
vi.mock('primevue/useconfirm', () => ({ useConfirm: () => ({ require: mocks.confirm }) }))
vi.mock('primevue/usetoast', () => ({ useToast: () => ({ add: vi.fn() }) }))
vi.mock('@/stores/training', () => ({ useTrainingStore: () => ({ deleteSession: mocks.deleteSession }) }))

const session = (over = {}) => ({
  id: 4, title: 'Zeltlager', date: '2030-01-01', start_time: '18:00:00', end_time: '20:00:00', status: 'published', location: 'Wiese',
  can_manage_plan: true, linked_service_id: null, blocks: [{ id: 1 }], ...over,
}) as unknown as TrainingSessionDetail

function mountHeader(over = {}) {
  return shallowMount(TrainingSessionHeader, { props: { sessionId: 4, session: session(over), view: 'participation' }, global: { stubs: { RouterLink: true } } })
}
const actionsOf = (wrapper: ReturnType<typeof mountHeader>) => wrapper.findComponent(ActionSheet).props('actions') as SheetAction[]

describe('TrainingSessionHeader on a phone', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.resetAllMocks()
    mocks.query = {}
    Object.defineProperty(window, 'innerWidth', { configurable: true, value: 390 })
  })
  afterEach(() => { Object.defineProperty(window, 'innerWidth', { configurable: true, value: 1024 }) })

  it('offers planning actions only to people who may plan', () => {
    expect(actionsOf(mountHeader()).map(action => action.key)).toEqual(['run', 'edit', 'handout', 'copy', 'delete'])
    expect(actionsOf(mountHeader({ can_manage_plan: false })).map(action => action.key)).toEqual(['run', 'handout'])
  })

  it('deletes only after the question', async () => {
    mocks.deleteSession.mockResolvedValue(undefined)
    const wrapper = mountHeader()
    actionsOf(wrapper).find(action => action.key === 'delete')!.command()
    const request = mocks.confirm.mock.calls[0]![0]
    expect(request.header).toBe('„Zeltlager“ löschen?')
    expect(mocks.deleteSession).not.toHaveBeenCalled()
    request.accept()
    await flushPromises()
    expect(mocks.deleteSession).toHaveBeenCalledWith(4, { deleteLinkedService: false })
    expect(wrapper.emitted('deleted')).toHaveLength(1)
  })
})

describe('TrainingViewSwitch', () => {
  beforeEach(() => { setActivePinia(createPinia()); vi.resetAllMocks(); mocks.query = {} })

  it('shows new answers and replaces the page, so that "back" leaves the exercise', () => {
    useParticipationStore().newResponses = { 4: 2 }
    const control = shallowMount(TrainingViewSwitch, { props: { sessionId: 4, view: 'plan' } }).findComponent({ name: 'SegmentedControl' })
    expect(control.props('options')[1]).toMatchObject({ label: 'Teilnahme', count: 2, countLabel: '2 neue Rückmeldungen' })
    control.vm.$emit('update:modelValue', 'participation')
    expect(mocks.replace).toHaveBeenCalledWith({ name: 'training-participation', params: { id: 4 }, query: {} })
  })

  it('returns to the open editor on a tablet', () => {
    mocks.query = { edit: '1' }
    const control = shallowMount(TrainingViewSwitch, { props: { sessionId: 4, view: 'participation' } }).findComponent({ name: 'SegmentedControl' })
    control.vm.$emit('update:modelValue', 'plan')
    expect(mocks.replace).toHaveBeenCalledWith({ name: 'training-planner', params: { id: 4 }, query: { edit: '1' } })
  })
})
