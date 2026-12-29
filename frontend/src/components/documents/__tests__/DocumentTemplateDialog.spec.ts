import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import DocumentTemplateDialog from '../molecules/DocumentTemplateDialog.vue'

const documentsApi = vi.hoisted(() => ({ create: vi.fn(), update: vi.fn() }))
vi.mock('@/api/documents', () => ({ documentsApi }))

async function upload(custom_fields: { key: string; similar: string }[]) {
  const saved = { id: 5, name: 'Urkunde', original_filename: 'urkunde.docx', custom_fields }
  documentsApi.create.mockResolvedValue({ data: saved })
  documentsApi.update.mockResolvedValue({ data: { ...saved, custom_fields: [] } })
  const wrapper = mount(DocumentTemplateDialog, {
    props: { visible: true, template: null, scopes: [{ id: 1, name: 'Nord' }], defaultScope: 1 },
    global: { plugins: [PrimeVue], stubs: { Dialog: { template: '<div><slot /><slot name="footer" /></div>' } } },
  })
  await choose(wrapper)
  return wrapper
}

async function choose(wrapper: ReturnType<typeof mount>) {
  const input = wrapper.find('#template-file')
  Object.defineProperty(input.element, 'files', { value: [new File(['x'], 'urkunde.docx')], configurable: true })
  await input.trigger('change')
  await wrapper.find('form').trigger('submit')
  await flushPromises()
}

describe('DocumentTemplateDialog', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    vi.stubGlobal('matchMedia', () => ({ matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() }))
  })

  it('closes when the template has no own fields', async () => {
    expect((await upload([])).emitted('saved')).toHaveLength(1)
  })

  it('shows own fields with a possible typo and replaces the file of the same template', async () => {
    const wrapper = await upload([{ key: 'jahr', similar: '' }, { key: 'vornahme', similar: 'vorname' }])
    expect(wrapper.emitted('saved')).toBeUndefined()
    expect(wrapper.text()).toContain('{{ jahr }}')
    expect(wrapper.text()).toContain('Es gibt „vorname“')
    await wrapper.findAll('button').find((button) => button.text() === 'Datei ersetzen')!.trigger('click')
    await choose(wrapper)
    expect(documentsApi.create).toHaveBeenCalledOnce()
    expect(documentsApi.update).toHaveBeenCalledWith(5, expect.anything())
    expect(wrapper.emitted('saved')).toHaveLength(1)
  })
})
