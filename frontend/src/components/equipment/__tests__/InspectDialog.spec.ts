import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import ToastService from 'primevue/toastservice'
import type { AssetDetail } from '@/types/equipment'

const api = vi.hoisted(() => ({ inspectionTypes: vi.fn(), inspect: vi.fn() }))
vi.mock('@/api/equipment', () => ({ equipmentApi: api }))

import InspectDialog from '../InspectDialog.vue'

const checklist = [
  { position: 1, label: 'Schließdruck', kind: 'numeric', min: '1', max: '3.9' },
  { position: 2, label: 'Sichtprüfung', kind: 'boolean' },
  { position: 3, label: 'Hinweis', kind: 'text' },
]

async function openDialog(points: unknown[] = checklist) {
  api.inspect.mockReset().mockResolvedValue({ data: {} })
  api.inspectionTypes.mockResolvedValue({ data: [{ id: 7, code: '2J', name: 'Zweijahresprüfung', due_date: null, checklist: points }] })
  const wrapper = mount(InspectDialog, {
    props: { visible: true, asset: { id: 1, name: 'Vollmaske', number: 'M1' } as AssetDetail },
    global: {
      plugins: [PrimeVue, ToastService],
      stubs: { Dialog: { template: '<div><slot /></div>' }, Select: true, Textarea: true },
    },
  })
  await flushPromises()
  const save = () => wrapper.get('button[type="submit"]')
  return { wrapper, save }
}

describe('InspectDialog', () => {
  it('allows "passed" only with complete values in range', async () => {
    const { wrapper, save } = await openDialog()
    expect(save().attributes('disabled')).toBeDefined()
    expect(wrapper.text()).toContain('fehlen noch 2 Prüfpunkte')
    await wrapper.get('form').trigger('submit')
    expect(api.inspect).not.toHaveBeenCalled()

    await wrapper.get('#p-1').setValue('4,5')
    await wrapper.findAll('.yesno button')[0]!.trigger('click')
    expect(save().attributes('disabled')).toBeDefined()
    expect(wrapper.text()).toContain('1 Prüfpunkt ist nicht in Ordnung')

    await wrapper.get('#p-1').setValue('2,9')
    expect(save().attributes('disabled')).toBeUndefined()
    await wrapper.get('form').trigger('submit')
    expect(api.inspect).toHaveBeenCalledWith(1, expect.objectContaining({ result: 'passed', values: { 1: '2,9', 2: true } }))
  })

  it('allows "failed" with a single defect and types without checklist as before', async () => {
    const first = await openDialog()
    await first.wrapper.findAll('.segmented button').find((b) => b.text() === 'Nicht bestanden')!.trigger('click')
    expect(first.save().attributes('disabled')).toBeUndefined()
    const second = await openDialog([])
    expect(second.save().attributes('disabled')).toBeUndefined()
  })
})
