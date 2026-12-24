import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import type { WorkOrder } from '@/types/equipment'
import WorkshopCalendar from '../WorkshopCalendar.vue'

function order(id: number, overrides: Partial<WorkOrder> = {}): WorkOrder {
  return {
    id, workshop: 1, station: 3, source: 'due', source_display: 'Fällige Prüfung', title: 'Zweijahresprüfung', notes: '',
    asset: { id, name: 'Vollmaske', number: `M${id}`, group: 'GAS', model: '', size: '', status: 'ready', status_display: '', place_label: '', vehicle: null, compartment: '' },
    inspection_code: '2J', planned_for: '2026-10-14', due_date: '2026-10-20', position: 0, created_at: '', moved_at: '', closed_at: null, replacement: null, origin_vehicle: null, origin_compartment: '', swapped_back_at: null,
    ...overrides,
  }
}

function mountCalendar(orders: WorkOrder[]) {
  return mount(WorkshopCalendar, {
    props: { orders, stationNames: { 3: 'Prüfen' } },
    global: {
      stubs: {
        Button: { props: ['ariaLabel'], emits: ['click'], template: '<button type="button" :aria-label="ariaLabel" @click="$emit(\'click\')" />' },
        Dialog: { props: ['visible', 'header'], template: '<div v-if="visible" class="dialog-stub"><h3>{{ header }}</h3><slot /></div>' },
      },
    },
  })
}

describe('WorkshopCalendar', () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(new Date(2026, 9, 9, 12))
  })
  afterEach(() => { vi.useRealTimers() })

  it('uses the shared month grid and shows appointment and deadline separately', () => {
    const wrapper = mountCalendar([order(1), order(2, { planned_for: '2026-10-22' })])
    expect(wrapper.findAll('.cal-cell')).toHaveLength(35)
    const [inTime, late] = wrapper.findAll('.session-pill')
    expect(inTime!.attributes('aria-label')).toBe('Vollmaske GAS-M1 · Zweijahresprüfung · Frist 20.10.2026')
    expect(inTime!.classes()).not.toContain('session-pill--overdue')
    expect(late!.classes()).toContain('session-pill--overdue')
    expect(late!.attributes('aria-label')).toContain('Termin nach der Frist')
  })

  it('reschedules by dropping on a day, but not on the same day', async () => {
    const wrapper = mountCalendar([order(1)])
    const cell = (day: string) => wrapper.findAll('.cal-cell').find((c) => c.get('.cell-day').text() === day)!
    await wrapper.get('.session-pill').trigger('dragstart')
    await cell('14').trigger('drop')
    expect(wrapper.emitted('reschedule')).toBeUndefined()
    await wrapper.get('.session-pill').trigger('dragstart')
    await cell('16').trigger('drop')
    expect(wrapper.emitted('reschedule')![0]).toEqual([expect.objectContaining({ id: 1 }), '2026-10-16'])
  })

  it('lists missed and unplanned orders and changes a date from the day dialog', async () => {
    const wrapper = mountCalendar([order(1), order(2, { planned_for: '2026-10-05' }), order(3, { planned_for: null, due_date: null })])
    expect(wrapper.findAll('summary').map((s) => s.text())).toEqual(['Termin verstrichen (1)', 'Ohne Termin (1)'])
    await wrapper.get('button.cell-day[aria-label*="14. Oktober"]').trigger('click')
    await wrapper.get('.dialog-stub input[type="date"]').setValue('2026-10-15')
    expect(wrapper.emitted('reschedule')!.at(-1)).toEqual([expect.objectContaining({ id: 1 }), '2026-10-15'])
    await wrapper.get('.dialog-stub .order__main').trigger('click')
    expect(wrapper.emitted('open')).toHaveLength(1)
  })
})
