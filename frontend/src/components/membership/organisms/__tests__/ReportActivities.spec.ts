import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import ReportAnswers from '../ReportAnswers.vue'
import ReportCounts from '../ReportCounts.vue'
import ReportServices from '../ReportServices.vue'
import type { ReportAnswer, ReportCount } from '@/types/membership'
import ServiceReportFields from '@/components/servicebook/molecules/ServiceReportFields.vue'
import type { ReportTopic, Service } from '@/types/servicebook'

const answer = (key: string, values: Partial<ReportAnswer> = {}): ReportAnswer =>
  ({ key, label: key, services: 0, computed: null, manual: null, value: null, ...values })

describe('ReportAnswers', () => {
  it('names the source, stores an answer and closes the open questions with one click', async () => {
    const wrapper = mount(ReportAnswers, { props: { editable: true, answers: [
      answer('schools', { services: 2, computed: true, value: true }), answer('ctif'), answer('own_speaker', { services: null }),
    ] } })
    expect(wrapper.text()).toContain('aus 2 Diensten')
    const [yes, no] = wrapper.findAll('li')[0]!.findAll('button')
    expect(yes!.attributes('aria-pressed')).toBe('true')
    await no!.trigger('click')
    await wrapper.get('.adm-button').trigger('click')
    expect(wrapper.emitted('answer')).toEqual([[{ schools: false }], [{ ctif: false, own_speaker: false }]])
  })
})

describe('ReportCounts', () => {
  const count: ReportCount = { key: 'sport', label: 'Sport', computed: 4, manual: 9, value: 9 }

  it('lets the services decide again', async () => {
    const wrapper = mount(ReportCounts, { props: { editable: true, counts: [count] } })
    expect(wrapper.text()).toContain('von Hand')
    await wrapper.get('.reset').trigger('click')
    await wrapper.get('input').setValue('')
    expect(wrapper.emitted('count')).toEqual([[{ sport: null }], [{ sport: null }]])
  })

  it('offers no fields in a finalized report', () => {
    expect(mount(ReportCounts, { props: { editable: false, counts: [count] } }).find('input').exists()).toBe(false)
  })
})

describe('ReportServices', () => {
  const service = (id: number, topic: string, values: Partial<Service> = {}) =>
    ({ id, topic, start: '2026-03-01T18:00:00Z', department: 1, report_category: '', ...values }) as Service
  const services = [service(1, 'Sport'), service(2, 'Sport'), service(3, 'Sport', { report_category: 'games' }), service(4, 'Funk')]
  const open = () => mount(ReportServices, {
    props: { services, loading: false, saving: false, editable: () => true },
    global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } },
  })

  it('shows open services and offers the same choice for services of the same name', async () => {
    const wrapper = open()
    expect(wrapper.findAll('li')).toHaveLength(3)
    await wrapper.findAll('select')[0]!.setValue('sport')
    await wrapper.get('.services__offer button').trigger('click')
    expect(wrapper.emitted('assign')).toEqual([[[1], 'sport'], [[2], 'sport']])
  })

  it('keeps a row in place after the choice', async () => {
    const wrapper = open()
    await wrapper.setProps({ services: services.map((entry) => (entry.id === 1 ? { ...entry, report_category: 'sport' as const } : entry)) })
    expect(wrapper.findAll('li')).toHaveLength(3)
  })
})

describe('ServiceReportFields', () => {
  it('keeps the rarely needed questions folded until one is answered', () => {
    const render = (topics: ReportTopic[]) => mount(ServiceReportFields, { props: { category: '', topics } })
    expect(render([]).get('details').attributes('open')).toBeUndefined()
    expect(render(['recruiting']).get('details').attributes('open')).toBeDefined()
  })
})
