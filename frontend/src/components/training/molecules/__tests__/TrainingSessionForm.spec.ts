import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import type { TrainingSessionDetail } from '@/types/training'

vi.mock('@/api', () => ({ default: { get: vi.fn().mockResolvedValue({ data: { results: [], count: 0 } }) } }))
vi.mock('@/composables/useClientConfiguration', () => ({
  useClientConfiguration: () => ({ configuration: { training_start_time: '18:00', training_end_time: '20:00' }, refresh: () => Promise.resolve() }),
}))

import TrainingSessionForm from '../TrainingSessionForm.vue'

const saved = { id: 3, title: 'Knoten', date: '2026-10-14', start_time: '18:00', end_time: '20:00', groups: [], department: 1 } as unknown as TrainingSessionDetail

async function submitted(over: Partial<TrainingSessionDetail>, change?: boolean) {
  const wrapper = mount(TrainingSessionForm, { props: { initialData: { ...saved, ...over }, draftOnly: true }, global: { plugins: [PrimeVue], stubs: { DatePicker: true } } })
  await flushPromises()
  if (change !== undefined) await wrapper.get('#training-calendar-feed').setValue(change)
  await wrapper.findAll('button').find(b => b.text() === 'Übernehmen')!.trigger('click')
  return { wrapper, draft: wrapper.emitted('draft')![0]![0] as { in_calendar_feed: boolean } }
}

describe('TrainingSessionForm: calendar link of the department', () => {
  beforeEach(() => { setActivePinia(createPinia()) })

  it('takes a single exercise out and keeps the saved choice', async () => {
    expect((await submitted({ in_calendar_feed: true })).draft.in_calendar_feed).toBe(true)
    expect((await submitted({ in_calendar_feed: true }, false)).draft.in_calendar_feed).toBe(false)
    expect((await submitted({ in_calendar_feed: false })).draft.in_calendar_feed).toBe(false)
  })

  it('explains instead of asking for services of selected people', async () => {
    const { wrapper } = await submitted({ restricted: true })
    expect(wrapper.find('#training-calendar-feed').exists()).toBe(false)
    expect(wrapper.text()).toContain('nicht im Kalender-Link')
  })
})
