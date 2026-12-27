import { describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import type { CrewCandidate, RespiratoryEntry } from '@/types/operations'
import ReportQuestions from '../molecules/ReportQuestions.vue'
import VehicleCrewStep from '../organisms/VehicleCrewStep.vue'
import VehicleRespiratoryStep from '../organisms/VehicleRespiratoryStep.vue'
import VehicleTimesStep from '../organisms/VehicleTimesStep.vue'

const require = vi.fn()
vi.mock('primevue/useconfirm', () => ({ useConfirm: () => ({ require }) }))

const seats = [{ key: 'driver', label: 'Maschinist', row: 1, respiratory: false }, { key: 'attack_1', label: 'Angriff, Führung', row: 2, respiratory: true }]
const candidates: CrewCandidate[] = [
  { id: 1, name: 'Mia Muster', department: 'Mitte', on_vehicle: '', may_drive: null, respiratory_ready: null },
  { id: 2, name: 'Tom Beispiel', department: 'Mitte', on_vehicle: 'LF 10', may_drive: null, respiratory_ready: null },
]
const names = new Map(candidates.map((person) => [person.id, person.name]))
const crewStep = (crew = [{ seat: 'driver', member: 1 }]) =>
  mount(VehicleCrewStep, { props: { seats, crew, candidates, names, otherDepartments: false, vehicleName: 'HLF 20' } })

describe('VehicleCrewStep', () => {
  it('starts at the first free seat and offers only people without a seat', () => {
    const wrapper = crewStep()
    expect(wrapper.get('.picker h3').text()).toBe('Angriff, Führung besetzen')
    expect(wrapper.findAll('.picker li').map((item) => item.text())).toEqual(['Tom Beispielauf LF 10'])
  })

  it('asks before moving somebody from another vehicle', async () => {
    const wrapper = crewStep()
    await wrapper.get('.picker li button').trigger('click')
    expect(wrapper.emitted('change')).toBeUndefined()
    require.mock.calls[0]?.[0].accept()
    expect(wrapper.emitted('change')?.[0]).toEqual([[{ seat: 'driver', member: 1 }, { seat: 'attack_1', member: 2, switched: true }]])
  })

  it('frees a seat', async () => {
    const wrapper = crewStep()
    await wrapper.findAll('.seat')[0]?.trigger('click')
    await wrapper.findAll('.picker button').find((button) => button.text() === 'Platz frei machen')?.trigger('click')
    expect(wrapper.emitted('change')?.[0]).toEqual([[]])
  })
})

describe('VehicleCrewStep, breathing apparatus', () => {
  const wrapper = mount(VehicleCrewStep, {
    props: {
      seats, crew: [{ seat: 'driver', member: 1 }, { seat: 'attack_1', member: 2 }], names, otherDepartments: false, vehicleName: 'HLF 20',
      candidates: candidates.map((person) => ({ ...person, respiratory_ready: false })),
    },
  })

  it('hints only on seats with an apparatus and keeps the seat', async () => {
    const [driver, attack] = wrapper.findAll('.seat')
    expect(driver?.text()).not.toContain('Atemschutz prüfen')
    expect(attack?.text()).toContain('Atemschutz prüfen')
    await attack?.trigger('click')
    expect(wrapper.get('[role="status"]').text()).toContain('Tom Beispiel')
    expect(wrapper.emitted('change')).toBeUndefined()
  })

  it('shows one group per row', () => {
    expect(wrapper.findAll('.row-seats').map((row) => row.attributes('aria-label'))).toEqual(['Sitzreihe 1', 'Sitzreihe 2'])
  })
})

describe('VehicleCrewStep, driving licence', () => {
  const withLicence = (mayDrive: boolean | null) =>
    mount(VehicleCrewStep, {
      props: {
        seats, crew: [{ seat: 'driver', member: 1 }], names, otherDepartments: false, vehicleName: 'HLF 20', licence: 'C',
        candidates: candidates.map((person) => ({ ...person, may_drive: person.id === 1 ? mayDrive : true })),
      },
    })

  it('warns about a driver without proof but keeps the seat', async () => {
    const wrapper = withLicence(false)
    expect(wrapper.findAll('.seat')[0]?.text()).toContain('Führerschein prüfen')
    await wrapper.findAll('.seat')[0]?.trigger('click')
    expect(wrapper.get('[role="status"]').text()).toContain('Klasse C')
    expect(wrapper.emitted('change')).toBeUndefined()
  })

  it.each([true, null])('says nothing when the answer is %s', (mayDrive) => {
    expect(withLicence(mayDrive).text()).not.toContain('Führerschein prüfen')
  })
})

describe('VehicleTimesStep', () => {
  it('puts a time after midnight on the day after the time before', async () => {
    const departed = new Date(2026, 11, 23, 23, 50).toISOString()
    const wrapper = mount(VehicleTimesStep, {
      props: { alarmAt: new Date(2026, 11, 23, 23, 42).toISOString(), times: { departed_at: departed, arrived_at: null, left_at: null, returned_at: null, kilometres: null } },
    })
    await wrapper.get('#t-returned_at').setValue('01:15')
    expect(wrapper.emitted('change')?.[0]).toEqual([{ departed_at: departed, arrived_at: null, left_at: null, returned_at: new Date(2026, 11, 24, 1, 15).toISOString(), kilometres: null }])
  })
})

describe('VehicleRespiratoryStep', () => {
  const entry: RespiratoryEntry = { member: 2, breathing_apparatus: null, mask: 8, pressure_start: 110, pressure_end: 300, respiratory_minutes: null }
  const step = (entries: RespiratoryEntry[]) =>
    mount(VehicleRespiratoryStep, { props: { entries, crew: [{ seat: 'driver', member: 1 }, { seat: 'attack_1', member: 2 }], seats, names, people: [], load: [], assets: [] } })

  it('lists the attack team first', () => {
    expect(step([]).findAll('.name strong').map((name) => name.text())).toEqual(['Tom Beispiel', 'Mia Muster'])
  })

  it('warns about swapped pressures and adds a second use with the same mask', async () => {
    const wrapper = step([entry])
    expect(wrapper.get('[role="alert"]').text()).toContain('über dem Druck vorher')
    await wrapper.findAll('button').find((button) => button.text() === 'Ging noch einmal vor')?.trigger('click')
    expect(wrapper.emitted('change')?.[0]).toEqual([[entry, { member: 2, breathing_apparatus: null, mask: 8, pressure_start: null, pressure_end: null, respiratory_minutes: null }]])
  })
})

describe('ReportQuestions', () => {
  it('toggles answers and clears a choice with a second tap', async () => {
    const schema = { elements: [{ id: 'a', key: 'art', type: 'choice' as const, label: 'Art', options: ['Zimmer', 'Keller'] }] }
    const wrapper = mount(ReportQuestions, { props: { schema, answers: { art: 'Zimmer' } } })
    const [room, cellar] = wrapper.findAll('.chip')
    expect(room?.attributes('aria-pressed')).toBe('true')
    await cellar?.trigger('click')
    await room?.trigger('click')
    expect(wrapper.emitted('change')).toEqual([[{ art: 'Keller' }], [{}]])
  })
})
