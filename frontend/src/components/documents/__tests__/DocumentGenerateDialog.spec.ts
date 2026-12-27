import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import DocumentGenerateDialog from '../organisms/DocumentGenerateDialog.vue'
import type { DocumentTemplate } from '@/types/documents'

const documentsApi = vi.hoisted(() => ({ list: vi.fn(), generate: vi.fn() }))
const membersApi = vi.hoisted(() => ({ list: vi.fn() }))
const downloadBlob = vi.hoisted(() => vi.fn())
vi.mock('@/api/documents', () => ({ documentsApi }))
vi.mock('@/api/members', () => ({ membersApi }))
vi.mock('@/utils/downloadBlob', () => ({ downloadBlob }))

const template = { id: 5, name: 'Urkunde', description: '', original_filename: 'urkunde.docx', kind: 'member', is_active: true } as DocumentTemplate

async function render(props = {}) {
  const wrapper = mount(DocumentGenerateDialog, {
    props: { visible: true, selected: [3, 1], filters: { group: 7 }, matchCount: 2, ...props },
    global: {
      plugins: [PrimeVue],
      stubs: { Dialog: { template: '<div><slot /><slot name="footer" /></div>' } },
    },
  })
  await flushPromises()
  return wrapper
}

describe('DocumentGenerateDialog (issue #71)', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    vi.stubGlobal('matchMedia', () => ({ matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() }))
    documentsApi.list.mockResolvedValue({ data: { results: [template, { ...template, id: 6, is_active: false }] } })
    documentsApi.generate.mockResolvedValue({ data: new Blob(['x']) })
    membersApi.list.mockResolvedValue({ data: { results: [{ id: 8 }, { id: 9 }] } })
  })

  it('fills the only active template for the ticked members', async () => {
    const wrapper = await render()
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(documentsApi.generate).toHaveBeenCalledWith(5, [3, 1])
    expect(downloadBlob).toHaveBeenCalledOnce()
    expect(wrapper.emitted('done')).toEqual([[2]])
  })

  it('names the file after the format of the template', async () => {
    documentsApi.list.mockResolvedValue({ data: { results: [{ ...template, original_filename: 'Urkunde.PPTX' }] } })
    const wrapper = await render()
    expect(wrapper.text()).toContain('PowerPoint-Datei erstellen')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(downloadBlob.mock.calls[0]![1]).toMatch(/^Urkunde .*\.pptx$/)
  })

  it('uses the filters of the list when nobody is ticked', async () => {
    const wrapper = await render({ selected: [] })
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(membersApi.list).toHaveBeenCalledWith({ group: 7, offset: 0, limit: 201 })
    expect(documentsApi.generate).toHaveBeenCalledWith(5, [8, 9])
  })

  it('stops above the limit', async () => {
    const wrapper = await render({ selected: [], matchCount: 201 })
    expect(wrapper.text()).toContain('Höchstens 200')
    await wrapper.find('form').trigger('submit')
    expect(documentsApi.generate).not.toHaveBeenCalled()
  })

  it('shows why the server refused, although the answer is a file response', async () => {
    const data = new Blob([JSON.stringify({ detail: 'Angaben, die du nicht sehen darfst: Straße.' })])
    data.text = async () => JSON.stringify({ detail: 'Angaben, die du nicht sehen darfst: Straße.' })
    documentsApi.generate.mockRejectedValue({ response: { status: 403, data } })
    const wrapper = await render()
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(wrapper.text()).toContain('nicht sehen darfst: Straße')
    expect(wrapper.emitted('done')).toBeUndefined()
  })

  it('leads to the templates when there is none', async () => {
    documentsApi.list.mockResolvedValue({ data: { results: [] } })
    const wrapper = await render()
    expect(wrapper.text()).toContain('Noch keine Vorlage')
  })
})
