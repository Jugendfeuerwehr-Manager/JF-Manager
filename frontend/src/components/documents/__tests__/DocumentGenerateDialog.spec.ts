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

const template = { id: 5, name: 'Urkunde', description: '', original_filename: 'urkunde.docx', is_active: true, custom_fields: [] } as unknown as DocumentTemplate

const lena = { id: 3, name: 'Lena', lastname: 'Weber' }
const finn = { id: 1, name: 'Finn', lastname: 'Berger' }

async function render(props = {}) {
  const wrapper = mount(DocumentGenerateDialog, {
    props: { visible: true, selected: [lena, finn], filters: { group: 7 }, matchCount: 2, ...props },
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
    expect(documentsApi.generate).toHaveBeenCalledWith(5, [3, 1], undefined)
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
    expect(documentsApi.generate).toHaveBeenCalledWith(5, [8, 9], undefined)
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

  describe('own fields of the template', () => {
    beforeEach(() => {
      vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })
      const custom_fields = [{ key: 'jahr', similar: '' }, { key: 'platz', similar: 'plz' }]
      documentsApi.list.mockResolvedValue({ data: { results: [{ ...template, custom_fields }] } })
    })

    async function fieldsStep(props = {}) {
      const wrapper = await render(props)
      await wrapper.find('form').trigger('submit')
      await flushPromises()
      return wrapper
    }

    async function individually(wrapper: Awaited<ReturnType<typeof render>>, index: number) {
      await wrapper.findAll('button').filter((button) => button.text() === 'Je Mitglied')[index]!.trigger('click')
    }

    function paste(text: string) {
      return { clipboardData: { getData: () => text } }
    }

    it('asks for them before anything is created', async () => {
      const wrapper = await render()
      expect(wrapper.text()).toContain('Im nächsten Schritt füllst du aus: Jahr, Platz.')
      expect(wrapper.text()).toContain('Weiter')
      await wrapper.find('form').trigger('submit')
      await flushPromises()
      expect(documentsApi.generate).not.toHaveBeenCalled()
      expect(wrapper.text()).toContain('2 Angaben sind noch leer')
      expect(wrapper.text()).toContain('„plz“')
    })

    it('sends one content for everyone and others per member', async () => {
      const wrapper = await fieldsStep()
      await wrapper.find('#custom-jahr').setValue('2026')
      await individually(wrapper, 1)
      await wrapper.find('[data-cell="1-0"]').setValue('2')
      expect(wrapper.text()).toContain('Eine Angabe ist noch leer')
      await wrapper.find('form').trigger('submit')
      await flushPromises()
      expect(documentsApi.generate).toHaveBeenCalledWith(5, [3, 1], {
        shared_values: { jahr: '2026' },
        member_values: { 3: { platz: '' }, 1: { platz: '2' } },
      })
      expect(wrapper.emitted('done')).toEqual([[2]])
    })

    it('starts the table with the common content', async () => {
      const wrapper = await fieldsStep()
      await wrapper.find('#custom-jahr').setValue('2026')
      await individually(wrapper, 0)
      expect(wrapper.findAll('[data-cell]').map((input) => (input.element as HTMLInputElement).value)).toEqual(['2026', '2026'])
    })

    it('spreads cells copied from a spreadsheet and names what did not fit', async () => {
      const wrapper = await fieldsStep()
      await individually(wrapper, 0)
      await individually(wrapper, 1)
      await wrapper.find('[data-cell="0-0"]').trigger('paste', paste('2025\t1\r\n2026\t2\r\n'))
      const values = () => wrapper.findAll('[data-cell]').map((input) => (input.element as HTMLInputElement).value)
      expect(values()).toEqual(['2025', '1', '2026', '2'])
      expect(wrapper.text()).toContain('2 Zeilen eingefügt.')
      await wrapper.find('[data-cell="1-1"]').trigger('paste', paste('7\tx\n8\ty'))
      expect(values()).toEqual(['2025', '1', '2026', '7'])
      expect(wrapper.text()).toContain('Nicht in die Tabelle gepasst: 1 Zeile und 1 Spalte')
    })

    it('lists the matches of the filters and keeps the entries when going back', async () => {
      membersApi.list.mockResolvedValue({ data: { results: [{ id: 8, name: 'Mila', lastname: 'Kurz' }, { id: 9, name: 'Tom', lastname: 'Lang' }] } })
      const wrapper = await fieldsStep({ selected: [] })
      await wrapper.find('#custom-jahr').setValue('2026')
      await individually(wrapper, 1)
      expect(wrapper.text()).toContain('Kurz, Mila')
      await wrapper.findAll('button').find((button) => button.text() === 'Zurück')!.trigger('click')
      await wrapper.find('form').trigger('submit')
      await flushPromises()
      expect((wrapper.find('#custom-jahr').element as HTMLTextAreaElement).value).toBe('2026')
    })
  })
})
