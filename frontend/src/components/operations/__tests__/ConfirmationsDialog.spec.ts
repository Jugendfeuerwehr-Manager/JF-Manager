import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import type { AxiosResponse, InternalAxiosRequestConfig } from 'axios'
import PrimeVue from 'primevue/config'
import { operationsApi } from '@/api/operations'
import type { ConfirmationOptions, ConfirmationPerson, Operation } from '@/types/operations'
import ConfirmationsDialog from '../organisms/ConfirmationsDialog.vue'

vi.mock('primevue/usetoast', () => ({ useToast: () => ({ add: vi.fn() }) }))
vi.mock('@/api/operations', async (original) => ({ ...(await original<typeof import('@/api/operations')>()), operationsApi: { confirmations: vi.fn(), sendConfirmations: vi.fn(), confirmationFile: vi.fn() } }))

const response = <T,>(data: T): AxiosResponse<T> => ({ data, status: 200, statusText: 'OK', headers: {}, config: { headers: {} } as InternalAxiosRequestConfig })
const person = (extra: Partial<ConfirmationPerson>): ConfirmationPerson => ({
  member: 1, name: 'Mia Muster', started_at: '2026-12-27T10:00:30Z', ended_at: '2026-12-27T12:00:00Z', has_email: true, last: null, ...extra,
})
const options = (people: ConfirmationPerson[], extra: Partial<ConfirmationOptions> = {}): ConfirmationOptions => ({ extra_minutes: 60, pdf_available: true, templates: [], people, ...extra })

async function open(data: ConfirmationOptions) {
  vi.mocked(operationsApi.confirmations).mockResolvedValue(response(data))
  const wrapper = mount(ConfirmationsDialog, {
    props: { visible: true, operation: { id: 3, alarm_at: '2026-12-27T10:00:30Z' } as Operation },
    global: { plugins: [PrimeVue], stubs: { Dialog: { template: '<div><slot /><slot name="footer" /></div>' } } },
  })
  await flushPromises()
  return wrapper
}

describe('ConfirmationsDialog', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  it('sends only to people with an address and leaves unchanged times to the server', async () => {
    const data = options([person({}), person({ member: 2, name: 'Tom Beispiel', has_email: false })])
    const wrapper = await open(data)
    vi.mocked(operationsApi.sendConfirmations).mockResolvedValue(response(data))
    expect(wrapper.text()).toContain('Ohne E-Mail-Adresse: Tom Beispiel')
    await wrapper.findAll('button').find((button) => button.text().startsWith('An 1 Person'))?.trigger('click')
    expect(operationsApi.sendConfirmations).toHaveBeenCalledWith(3, { extra_minutes: 60, template: null, people: [{ member: 1 }] })
  })

  it('does not select people who already got one', async () => {
    const wrapper = await open(options([person({ last: { status: 'sent', error: '', created_at: '', sent_at: '2026-12-27T13:00:00Z' } }), person({ member: 2 })]))
    expect(wrapper.text()).toContain('Alle auswählen (1 von 2)')
    expect(wrapper.text()).toContain('gesendet 27.12.2026')
  })

  it('needs an end and then sends the typed one', async () => {
    const wrapper = await open(options([person({ ended_at: null })]))
    const word = () => wrapper.findAll('button').find((button) => button.text() === 'Als Word herunterladen')
    expect(wrapper.text()).toContain('Bei Mia Muster fehlt das Ende')
    expect(word()?.attributes('disabled')).toBeDefined()
    await wrapper.findAll('input[type="datetime-local"]')[1]?.setValue('2026-12-27T14:00')
    vi.mocked(operationsApi.confirmationFile).mockRejectedValue(new Error('stop'))
    await word()?.trigger('click')
    expect(operationsApi.confirmationFile).toHaveBeenCalledWith(3, expect.objectContaining({ people: [{ member: 1, ended_at: new Date('2026-12-27T14:00').toISOString() }] }))
  })

  it('offers Word alone when the server cannot make a PDF', async () => {
    const wrapper = await open(options([person({})], { pdf_available: false }))
    expect(wrapper.text()).toContain('nicht eingerichtet')
    expect(wrapper.findAll('button').some((button) => button.text().includes('senden'))).toBe(false)
  })
})
