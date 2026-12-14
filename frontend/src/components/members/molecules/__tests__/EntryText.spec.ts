import { beforeEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { reactive } from 'vue'
import PrimeVue from 'primevue/config'
import EntryText from '../EntryText.vue'
import type { Event } from '@/types/events'

const store = vi.hoisted(() => ({ value: null as unknown as { revealedTexts: Record<number, string>, revealing: number | null, revealText: ReturnType<typeof vi.fn>, forgetText: ReturnType<typeof vi.fn> } }))
vi.mock('@/stores/events', () => ({ useEventsStore: () => store.value }))

const base: Event = {
  id: 7, member: 1, member_name: 'Tim Muster', type: 2, event_type: 'Rückmeldung Eltern', datetime: '2026-10-16T18:00:00+02:00',
  notes: null, concealed: true, has_text: true, service: null, service_label: null, parent_visible: true,
  published_at: '2026-10-16T19:00:00+02:00', created_at: '', created_by_name: '', updated_by_name: '', updated_at: '',
} as unknown as Event

function render(entry: Partial<Event> = {}) {
  return mount(EntryText, { props: { entry: { ...base, ...entry } }, global: { plugins: [PrimeVue] } })
}

describe('EntryText (issue #58)', () => {
  beforeEach(() => {
    store.value = reactive({ revealedTexts: {}, revealing: null, revealText: vi.fn(), forgetText: vi.fn() })
  })

  it('shows internal text directly', () => {
    const wrapper = render({ concealed: false, notes: '<p>Intern</p>' })
    expect(wrapper.text()).toContain('Intern')
    expect(wrapper.find('button').exists()).toBe(false)
  })

  it('conceals parent-visible text until revealed and says the reveal is logged', async () => {
    const wrapper = render()
    expect(wrapper.text()).toContain('Einblenden wird protokolliert')
    await wrapper.find('button').trigger('click')
    expect(store.value.revealText).toHaveBeenCalledWith(7)
  })

  it('shows the revealed text and hides it again', async () => {
    store.value.revealedTexts[7] = '<p>Hat toll geholfen</p>'
    const wrapper = render()
    expect(wrapper.text()).toContain('Hat toll geholfen')
    await wrapper.find('button').trigger('click')
    expect(store.value.forgetText).toHaveBeenCalledWith(7)
  })

  it('offers no reveal for entries without text', () => {
    const wrapper = render({ has_text: false })
    expect(wrapper.text()).toContain('Kein Text hinterlegt')
    expect(wrapper.find('button').exists()).toBe(false)
  })
})
