import { beforeEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { useSeatPlansStore } from '@/stores/seatPlans'
import SeatPlanDialog from '../organisms/SeatPlanDialog.vue'

vi.mock('primevue/useconfirm', () => ({ useConfirm: () => ({ require: vi.fn() }) }))
const seat = (key: string, label: string, row: number, respiratory = false) => ({ key, label, row, respiratory })
const owners = [{ id: 5, key: 5, name: 'Mitte' }]

describe('SeatPlanDialog', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    useSeatPlansStore().options.presets = [
      { key: 'gruppe', name: 'Löschgruppenfahrzeug (Gruppe, 1/8)', seats: [seat('driver', 'Maschinist', 1), seat('leader', 'Einheitsführung', 1), seat('attack_1', 'Angriff', 2, true)] },
    ]
  })
  const open = () => mount(SeatPlanDialog, {
    props: { visible: true, plan: {}, owners },
    global: { plugins: [PrimeVue], stubs: { Dialog: { template: '<div><slot /></div>' }, Select: true } },
  })

  it('starts with the preset and saves added and moved seats by row', async () => {
    const save = vi.spyOn(useSeatPlansStore(), 'save').mockResolvedValue(true)
    const wrapper = open()
    expect(wrapper.findAll('.seat')).toHaveLength(3)
    await wrapper.get('[aria-label="Angriff nach vorn"]').trigger('click')
    await wrapper.findAll('button').find((button) => button.text() === 'Weitere Sitzreihe')?.trigger('click')
    await wrapper.findAll('.seat').at(-1)?.get('input').setValue('Melder')
    await wrapper.get('form').trigger('submit')
    expect(save).toHaveBeenCalledWith({
      id: undefined, department: 5, name: 'Löschgruppenfahrzeug',
      seats: [seat('driver', 'Maschinist', 1), seat('leader', 'Einheitsführung', 1), seat('attack_1', 'Angriff', 1, true), seat('', 'Melder', 2)],
    })
  })

  it('does not offer to remove driver and leader', () => {
    expect(open().findAll('[aria-label$="entfernen"]').map((button) => button.attributes('aria-label'))).toEqual(['Angriff entfernen'])
  })
})
