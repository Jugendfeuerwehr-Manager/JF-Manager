import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { portalApi } from '@/api/portal'
import PortalFeedbackView from '../PortalFeedbackView.vue'
import { usePortalStore } from '@/stores/portal'

const route = vi.hoisted(() => ({ query: {} as Record<string, string> }))
vi.mock('vue-router', () => ({ useRoute: () => route }))
vi.mock('@/api/portal', () => ({ portalApi: { me: vi.fn(), feedback: vi.fn() } }))

const people = [
  { id: 1, relation: 'self', first_name: 'Anna', last_name: 'Muster' },
  { id: 2, relation: 'child', first_name: 'Tim', last_name: 'Muster' },
]

function render() {
  return mount(PortalFeedbackView, { global: { plugins: [PrimeVue] } })
}

describe('PortalFeedbackView (issue #58)', () => {
  beforeEach(() => {
    setActivePinia(createPinia()); vi.clearAllMocks(); route.query = {}
    vi.mocked(portalApi.me).mockResolvedValue({ data: { account: { first_name: 'Anna', last_name: 'Muster', email: 'a@x.de' }, people } } as never)
    vi.mocked(portalApi.feedback).mockResolvedValue({ data: { count: 1, next: null, previous: null, results: [
      { id: 5, date: '2026-10-16T18:00:00+02:00', type: 'Rückmeldung Eltern', service: { date: '2026-10-16T18:00:00+02:00', topic: 'Knotenkunde' },
        text: '<p>Tim hat heute <strong>super</strong> mitgemacht.</p><img src="x" onerror="alert(1)">', author: 'Jan', edited: true },
    ] } } as never)
  })

  it('opens the person named in the link and shows the text with service and author', async () => {
    route.query = { person: '2' }
    const wrapper = render()
    await flushPromises()
    expect(usePortalStore().selectedPersonId).toBe(2)
    expect(portalApi.feedback).toHaveBeenCalledWith(2)
    expect(wrapper.text()).toContain('für Tim')
    expect(wrapper.text()).toContain('Knotenkunde')
    expect(wrapper.text()).toContain('Tim hat heute super mitgemacht.')
    expect(wrapper.text()).toContain('Jan · bearbeitet')
    expect(wrapper.find('img').exists()).toBe(false)
  })

  it('shows the empty state', async () => {
    vi.mocked(portalApi.feedback).mockResolvedValue({ data: { count: 0, next: null, previous: null, results: [] } } as never)
    const wrapper = render()
    await flushPromises()
    expect(wrapper.text()).toContain('Noch keine Rückmeldungen')
  })

  it('forgets the texts when the page closes', async () => {
    const wrapper = render()
    await flushPromises()
    wrapper.unmount()
    const { usePortalFeedbackStore } = await import('@/stores/portalFeedback')
    expect(usePortalFeedbackStore().entries).toEqual([])
  })
})
