import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { ref } from 'vue'
import ParticipationSettings from '../ParticipationSettings.vue'
import { participationApi } from '@/api/participation'
import { staffAudienceApi } from '@/api/staffAudience'

vi.mock('@/api/participation', () => ({
  participationApi: { config: vi.fn(), saveConfig: vi.fn(), registrations: vi.fn(), setRegistration: vi.fn(), validate: vi.fn(), preview: vi.fn() },
}))
vi.mock('@/api/staffAudience', () => ({ staffAudienceApi: { choices: vi.fn() } }))
vi.mock('@/composables/useRuleOptions', () => ({
  useRuleOptions: () => ({
    options: ref({ qualification: [], special_task: [], gender: [], group: [], status: [], department: [] }),
    loading: ref(false), error: ref(null), load: vi.fn(),
  }),
}))
const api = vi.mocked(participationApi)
const audienceApi = vi.mocked(staffAudienceApi)

const config = (over = {}) => ({
  session: 7, revision: 1, mode: 'opt_in', portal_visible: true, public_note: '', registration_opens_at: null,
  registration_closes_at: null, cancellation_closes_at: null, max_participants: 12, min_participants: 4, waitlist_mode: 'auto',
  eligibility: {}, effective: { start: '2030-01-01T18:00:00Z', registration_opens_at: null, registration_closes_at: '2029-12-30T18:00:00Z', cancellation_closes_at: '2030-01-01T16:00:00Z', staff_request: false, staff_response_closes_at: '2029-12-30T18:00:00Z', reminders: { open: [24], start: [] } },
  defaults: { mode: 'opt_out', registration_offset_h: 48, cancellation_offset_h: 2, waitlist_mode: 'auto', staff_request: false, staff_response_offset_h: 48, reminders_open: [24], reminders_start: [] },
  restricted: false, staff_request: null, staff_circles: [], staff_users: [], staff_response_closes_at: null, reminders: null,
  eligibility_summary: null, audience_notice: null, ...over,
})

async function mountPanel(over = {}) {
  api.config.mockResolvedValue({ data: config(over) } as never)
  api.preview.mockResolvedValue({ data: { summary: 'Keine besonderen Voraussetzungen', total: 41, eligible: 18, excluded: [], errors: {}, audience_notice: null } } as never)
  const wrapper = mount(ParticipationSettings, { props: { sessionId: 7 }, global: { plugins: [PrimeVue] } })
  await flushPromises()
  return wrapper
}

describe('ParticipationSettings', () => {
  beforeEach(() => { setActivePinia(createPinia()); vi.resetAllMocks() })

  it('edits positions: derived and locked maximum, staffing text, buttons with names', async () => {
    const slot = { id: 4, label: 'Wachführung', min: 1, max: 1, rule: {}, rule_summary: null, position: 0, seated: 0 }
    const staffing = { met: false, required: 1, fulfilled: 0, missing: [{ label: 'Wachführung', count: 1 }], text: 'Mindestbesetzung: 0 von 1 erfüllt – es fehlt 1× Wachführung', slots: [{ id: 4, label: 'Wachführung', min: 1, max: 1, seated: 0, free: 1, missing: 1 }] }
    const wrapper = await mountPanel({ slots: [slot], extra_places: 1, max_participants: 2, staffing })
    expect(wrapper.text()).toContain('Positionen und Mindestbesetzung')
    expect(wrapper.text()).toContain('es fehlt 1× Wachführung')
    const max = wrapper.get('#part-max')
    expect(max.attributes('disabled')).toBeDefined()
    expect((max.element as HTMLInputElement).value).toBe('2')
    expect(wrapper.find('button[aria-label="Wachführung entfernen"]').exists()).toBe(true)
    await wrapper.findAll('button').find(b => b.text().includes('Position hinzufügen'))!.trigger('click')
    await wrapper.get('#slot-1-label').setValue('Trupp')
    await wrapper.get('#slot-1-max').setValue('3')
    expect((wrapper.get('#part-max').element as HTMLInputElement).value).toBe('5')
    expect(wrapper.text()).toContain('Plätze gesamt: 5')
  })

  it('chooses staff, hides the service and sends only changed staff fields (issue #57)', async () => {
    audienceApi.choices.mockResolvedValue({ data: {
      circles: [{ id: 5, department: 1, name: 'Führung', users: [2], roles: [], is_default: false, archived: false, version: 1, member_ids: [2] }],
      default_member_ids: [1, 2], default_right: 'servicebook.change_attendance',
      people: [{ id: 1, name: 'Anna Auer' }, { id: 2, name: 'Bert Berg' }], roles: [],
    } } as never)
    const wrapper = await mountPanel({ department: 1, staff_users: [99] })
    api.saveConfig.mockResolvedValue({ data: config({ department: 1 }) } as never)
    expect(wrapper.text()).toContain('Wie Abteilung (nein)')
    await wrapper.get('.audience__circle input').setValue(true)
    expect(wrapper.get('.audience [role="status"]').text()).toContain('Bert Berg')
    await wrapper.get('input[aria-describedby="part-restricted-hint"]').setValue(true)
    expect(wrapper.text()).toContain('Mitglieder und Eltern sehen diesen Dienst nicht')
    await wrapper.findAll('button').find(b => b.text() === 'Speichern')!.trigger('click')
    const body = api.saveConfig.mock.calls[0]![1]
    expect(body).toMatchObject({ restricted: true, staff_circles: [5] })
    // Unchanged fields stay out: 99 may have left the department and would be refused.
    for (const field of ['staff_users', 'staff_request', 'staff_response_closes_at', 'reminders']) expect(body).not.toHaveProperty(field)
  })

  it('starts own reminder times from those of the department', async () => {
    const wrapper = await mountPanel()
    expect(wrapper.text()).toContain('Ohne Rückmeldung: 1 Tag vor der Frist. Zugesagt: keine.')
    await wrapper.findAll('input[name="reminder-mode"]')[1]!.setValue()
    await wrapper.get('#part-reminders-open-add').setValue('72')
    api.saveConfig.mockResolvedValue({ data: config() } as never)
    await wrapper.findAll('button').find(b => b.text() === 'Speichern')!.trigger('click')
    expect(api.saveConfig.mock.calls[0]![1].reminders).toEqual({ open: [72, 24], start: [] })
  })

  it('enables capacity fields in opt_in and disables them with an explanation in opt_out', async () => {
    const wrapper = await mountPanel()
    const max = () => wrapper.find<HTMLInputElement>('#part-max')
    expect(max().element.disabled).toBe(false)
    expect(max().element.value).toBe('12')

    await wrapper.find('input[type="radio"][value="opt_out"]').setValue()
    expect(max().element.disabled).toBe(true)
    expect(max().element.value).toBe('')
    expect(wrapper.find<HTMLInputElement>('#part-min').element.disabled).toBe(true)
    expect(wrapper.find<HTMLSelectElement>('#part-waitlist').element.disabled).toBe(true)
    expect(wrapper.find('#part-capacity-note').text()).toContain('Im Modus „Abmeldung“')

    await wrapper.find('input[type="radio"][value="assignment"]').setValue()
    expect(max().element.disabled).toBe(false)
    expect(wrapper.text()).toContain('auf der Seite „Teilnahme“')
  })

  it('shows the live preview count and enables saving only with changes', async () => {
    const wrapper = await mountPanel()
    expect(wrapper.text()).toContain('18 von 41 Personen der Zielgruppe erfüllen die Voraussetzungen')
    const save = () => wrapper.findAll('button').find(b => b.text() === 'Speichern')!
    expect(save().attributes('disabled')).toBeDefined()
    await wrapper.find('#part-note').setValue('Treffpunkt 17:30')
    expect(save().attributes('disabled')).toBeUndefined()
    expect(wrapper.text()).toContain('Ungespeicherte Änderungen')
  })

  it('shows the 409 message with the choice between draft and server version', async () => {
    const wrapper = await mountPanel()
    api.saveConfig.mockRejectedValue(Object.assign(new Error('x'), { response: { status: 409, data: { code: 'stale', current: config({ revision: 2 }) } } }))
    await wrapper.find('#part-note').setValue('x')
    await wrapper.findAll('button').find(b => b.text() === 'Speichern')!.trigger('click')
    await flushPromises()
    expect(wrapper.find('[role="alert"]').text()).toContain('zwischenzeitlich von jemand anderem geändert')
    expect(wrapper.text()).toContain('Neue Fassung laden und Entwurf verwerfen')
  })

  it('disables all inputs for read-only viewers', async () => {
    api.config.mockResolvedValue({ data: config() } as never)
    api.preview.mockResolvedValue({ data: { summary: '', total: 0, eligible: 0, excluded: [], errors: {}, audience_notice: null } } as never)
    const wrapper = mount(ParticipationSettings, { props: { sessionId: 7, readonly: true }, global: { plugins: [PrimeVue] } })
    await flushPromises()
    expect(wrapper.findAll('fieldset[disabled]').length).toBeGreaterThan(2)
    expect(wrapper.text()).not.toContain('Speichern')
  })
})
