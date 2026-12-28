import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import AccidentFormView from '../AccidentFormView.vue'

const { api, push } = vi.hoisted(() => ({ api: { options: vi.fn(), create: vi.fn() }, push: vi.fn() }))
vi.mock('@/api/accidents', () => ({ accidentsApi: api }))
vi.mock('vue-router', () => ({ useRoute: () => ({ query: { einsatz: '7' } }), useRouter: () => ({ push }) }))

const Select = { props: ['modelValue', 'inputId', 'options'], emits: ['update:modelValue'], template: '<select :id="inputId" @change="$emit(\'update:modelValue\', Number($event.target.value))"><option v-for="o in options" :key="o.id" :value="o.id">{{ o.name }}</option></select>' }
const Textarea = { props: ['modelValue'], emits: ['update:modelValue'], template: '<textarea :value="modelValue" @input="$emit(\'update:modelValue\', $event.target.value)" />' }

const InputText = { props: ['modelValue'], emits: ['update:modelValue'], template: '<input :value="modelValue" @input="$emit(\'update:modelValue\', $event.target.value)" />' }
const Button = { props: ['label', 'disabled'], template: '<button :disabled="disabled">{{ label }}</button>' }

describe('AccidentFormView', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    api.options.mockResolvedValue({ data: { departments: [{ id: 1, name: 'Mitte' }], department: 1, source: { title: 'B 3 Zimmerbrand', place: 'Lindenweg 14', at: '2026-12-20T18:00:00Z' }, people: [{ id: 5, name: 'Anna Test' }] } })
  })

  it('takes place and operation over, sends the report and explains that it cannot be opened again', async () => {
    api.create.mockResolvedValue({ data: { id: 3, may_view: false } })
    const wrapper = mount(AccidentFormView, { global: { stubs: { Select, Textarea, InputText, Button, OverviewHeader: true, AppPage: { template: '<div><slot /></div>' } } } })
    await flushPromises()
    expect(api.options).toHaveBeenCalledWith({ operation: 7, session: undefined })
    const submit = wrapper.get('button[type="submit"]')
    expect(submit.attributes('disabled')).toBeDefined()
    await wrapper.get('#acc-member').setValue('5')
    const [description, injury] = wrapper.findAll('textarea')
    await description!.setValue('Ausgerutscht')
    await injury!.setValue('Prellung')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(api.create).toHaveBeenCalledWith(expect.objectContaining({ member: 5, department: 1, operation: 7, place: 'Lindenweg 14', happened_at: '2026-12-20T18:00:00.000Z' }))
    expect(wrapper.text()).toContain('nicht mehr öffnen')
    expect(wrapper.text()).not.toContain('Meldung öffnen')
  })
})
