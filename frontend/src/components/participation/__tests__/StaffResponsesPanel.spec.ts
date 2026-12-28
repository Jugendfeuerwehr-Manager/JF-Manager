import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { staffResponsesApi } from '@/api/duties'
import StaffResponsesPanel from '../StaffResponsesPanel.vue'

vi.mock('@/api/duties', () => ({ staffResponsesApi: { list: vi.fn(), record: vi.fn(), ask: vi.fn() } }))
const api = vi.mocked(staffResponsesApi)
const person = (user_id: number, name: string, state: string, over = {}) => ({ user_id, name, state, late: false, source: null, responded_at: null, version: 0, reason_category: '', reason_note: null, ...over })
const answers = (over = {}) => ({
  request: true, closes_at: '2027-01-11T19:00:00', requested_at: null, restricted: false, can_manage: true,
  counts: { yes: 1, no: 1, open: 1, total: 3 },
  people: [person(1, 'Anna Auer', 'yes'), person(2, 'Bert Berg', 'no', { reason_category: 'urlaub', late: true }), person(3, 'Cem Can', 'open')], ...over,
})

async function render(data = answers(), status = 'published') {
  api.list.mockResolvedValue({ data } as never)
  const wrapper = mount(StaffResponsesPanel, { props: { sessionId: 7, status }, global: { plugins: [PrimeVue] } })
  await flushPromises()
  return wrapper
}

describe('StaffResponsesPanel (issue #57)', () => {
  beforeEach(() => { setActivePinia(createPinia()); vi.resetAllMocks() })

  it('sums up the answers, records one and asks the rest', async () => {
    const wrapper = await render()
    expect(wrapper.text()).toContain('1 zugesagt · 1 abgesagt · 1 offen')
    expect(wrapper.text()).toContain('Urlaub · nach Frist')
    api.record.mockResolvedValue({ data: answers({ counts: { yes: 2, no: 1, open: 0, total: 3 } }) } as never)
    await wrapper.get('button[aria-label="Zusage von Cem Can erfassen"]').trigger('click')
    await flushPromises()
    expect(api.record).toHaveBeenCalledWith(7, 3, { state: 'yes', reason_category: '', reason_note: '', version: 0 })
    expect(wrapper.text()).toContain('2 zugesagt')
  })

  it('reports how many people were asked', async () => {
    const wrapper = await render()
    api.ask.mockResolvedValue({ data: { asked: 1, without_account: 0, response_requested_at: '2027-01-02T10:00:00' } } as never)
    await wrapper.findAll('button').find(b => b.text().includes('um Rückmeldung bitten'))!.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('Eine Person wurde um Rückmeldung gebeten.')
  })

  it('offers no actions to readers and stays away where staff are not asked', async () => {
    expect((await render(answers({ can_manage: false }))).findAll('button')).toHaveLength(0)
    expect((await render(answers({ request: false, people: [person(3, 'Cem Can', 'open')] }))).find('.staff').exists()).toBe(false)
  })
})
