import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { reactive } from 'vue'
import PrimeVue from 'primevue/config'
import EntryFormSheet from '../EntryFormSheet.vue'
import type { Event } from '@/types/events'

const m = vi.hoisted(() => ({ store: null as unknown as Record<string, unknown> & {
  createEvent: ReturnType<typeof vi.fn>, updateEvent: ReturnType<typeof vi.fn>, fetchEventTypes: ReturnType<typeof vi.fn>,
} }))
vi.mock('@/stores/events', () => ({ useEventsStore: () => m.store }))

const types = [
  { id: 1, name: 'Notiz', department: 1, parent_visible: false },
  { id: 2, name: 'Rückmeldung Eltern', department: 1, parent_visible: true },
]

function render(props: Record<string, unknown> = {}) {
  return mount(EntryFormSheet, {
    props: { memberId: 9, memberName: 'Tim Muster', canManageParentNotes: true, ...props },
    global: {
      plugins: [PrimeVue],
      stubs: {
        PortalSheet: { props: ['title', 'subtitle'], template: '<section><h2>{{ title }}</h2><p class="sub">{{ subtitle }}</p><slot /></section>' },
        TiptapEditor: { props: ['modelValue'], emits: ['update:modelValue'], template: '<textarea class="editor" :value="modelValue" @input="$emit(\'update:modelValue\', $event.target.value)" />' },
        RouterLink: { template: '<a><slot /></a>' },
      },
    },
  })
}

describe('EntryFormSheet (issue #58)', () => {
  beforeEach(() => {
    m.store = reactive({
      eventTypes: types, revealedTexts: {} as Record<number, string>,
      fetchEventTypes: vi.fn().mockResolvedValue(undefined),
      createEvent: vi.fn().mockResolvedValue({ id: 50 }),
      updateEvent: vi.fn().mockResolvedValue({ id: 50 }),
    }) as typeof m.store
  })

  it('preselects the parent type at the attendance and announces the notification', async () => {
    const wrapper = render({ serviceId: 11, serviceLabel: '16.10.2026 · Knoten', serviceDate: '2026-10-16T18:00:00+02:00', existingCount: 1 })
    await flushPromises()
    expect(wrapper.text()).toContain('1 Rückmeldung zu diesem Dienst')
    expect(wrapper.find('#entry-date').exists()).toBe(false)
    expect((wrapper.find('select').element as HTMLSelectElement).value).toBe('2')
    expect(wrapper.find('button[type="submit"]').text()).toBe('Speichern und Eltern informieren')
    await wrapper.find('.editor').setValue('<p>Super gemacht</p>')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(m.store.createEvent).toHaveBeenCalledWith(expect.objectContaining({
      member: 9, type: 2, service: 11, parent_visible: true, notes: '<p>Super gemacht</p>',
    }))
    expect(wrapper.emitted('saved')).toBeTruthy()
  })

  it('follows the type default for new entries', async () => {
    const wrapper = render()
    await flushPromises()
    await wrapper.find('select').setValue('1')
    expect(wrapper.find('button[type="submit"]').text()).toBe('Speichern')
    await wrapper.find('select').setValue('2')
    expect(wrapper.find('button[type="submit"]').text()).toBe('Speichern und Eltern informieren')
  })

  it('hides the switch and parent types without the right', async () => {
    const wrapper = render({ canManageParentNotes: false })
    await flushPromises()
    expect(wrapper.find('#entry-parent-visible').exists()).toBe(false)
    expect(wrapper.findAll('option').map(o => o.text())).not.toContain('Rückmeldung Eltern')
    await wrapper.find('select').setValue('1')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(m.store.createEvent.mock.calls[0]![0]).not.toHaveProperty('parent_visible')
  })

  it('does not notify again when editing a published entry', async () => {
    m.store.revealedTexts = { 7: '<p>Alt</p>' }
    const entry = { id: 7, type: 2, datetime: '2026-10-16T18:00:00+02:00', notes: null, concealed: true, parent_visible: true, published_at: '2026-10-16T19:00:00+02:00' } as unknown as Event
    const wrapper = render({ entry })
    await flushPromises()
    expect(wrapper.text()).toContain('Eintrag bearbeiten')
    expect((wrapper.find('.editor').element as HTMLTextAreaElement).value).toBe('<p>Alt</p>')
    expect(wrapper.find('button[type="submit"]').text()).toBe('Speichern')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(m.store.updateEvent).toHaveBeenCalledWith(7, expect.objectContaining({ parent_visible: true }))
  })

  it('asks for a type before saving', async () => {
    const wrapper = render()
    await flushPromises()
    await wrapper.find('form').trigger('submit')
    expect(wrapper.text()).toContain('Bitte einen Eintragstyp wählen.')
    expect(m.store.createEvent).not.toHaveBeenCalled()
  })
})
