import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { reactive } from 'vue'
import ServiceReportView from '../ServiceReportView.vue'
import { annualReportApi } from '@/api/membership'
import { servicesApi } from '@/api/servicebook'
import { useClientConfiguration } from '@/composables/useClientConfiguration'
import { useAuthStore } from '@/stores/auth'
import { useDepartmentsStore } from '@/stores/departments'
import type { UserInfo } from '@/types/common'
import { attendanceReport, reportPerson, reportService } from '@/utils/__tests__/attendanceReportFixture'
import { downloadBlob } from '@/utils/downloadBlob'
import { createPdfBlob } from '@/utils/pdfTheme'

const route = reactive({ query: {} as Record<string, string> })
const replace = vi.fn((target: { query: Record<string, string> }) => { route.query = target.query })
vi.mock('vue-router', async (original) => ({
  ...(await original<typeof import('vue-router')>()),
  useRoute: () => route,
  useRouter: () => ({ push: vi.fn(), replace }),
}))
vi.mock('@/api/servicebook', () => ({ servicesApi: { getAttendanceReport: vi.fn(), exportAttendanceReport: vi.fn() } }))
vi.mock('@/api/membership', () => ({ annualReportApi: { createSlides: vi.fn() } }))
vi.mock('@/api/branding', () => ({ brandingApi: { getPublicBranding: vi.fn().mockResolvedValue({ data: { title: 'JF Musterstadt' } }) } }))
vi.mock('@/utils/downloadBlob', () => ({ downloadBlob: vi.fn() }))
vi.mock('@/utils/pdfTheme', () => ({ loadPdfTheme: vi.fn().mockResolvedValue({ brandColor: '#b91c1c', orgName: 'JF Musterstadt', logo: null }), createPdfBlob: vi.fn() }))
vi.mock('@/components/common/PdfPages.vue', () => ({ __esModule: true, default: { template: '<div class="pdf-pages"></div>' } }))

const report = attendanceReport(
  [reportService(1, '2026-09-07', { topic: 'Löschangriff' }), reportService(2, '2026-10-05', { place: 'Kanal' })],
  [
    reportPerson(1, 'Aktiv, Ada', 'AA', { groups: ['Gruppe 1'] }),
    reportPerson(2, 'Bald, Ben', 'AF', { warnings: ['declining', 'missed_in_a_row'], missed_in_a_row: 3 }),
  ],
  [reportPerson(9, 'Lehr, Alex', 'A-')],
)

const calls = () => vi.mocked(servicesApi.getAttendanceReport).mock.calls.map(([params]) => params)

const DialogStub = { template: '<div role="dialog"><slot /><slot name="footer" /></div>' }

async function mountView(query: Record<string, string> = {}) {
  route.query = query
  const wrapper = mount(ServiceReportView, { global: { stubs: { RouterLink: { template: '<a><slot /></a>' }, Dialog: DialogStub }, directives: { tooltip: () => {} } } })
  await flushPromises()
  return wrapper
}

const button = (wrapper: Awaited<ReturnType<typeof mountView>>, text: string) =>
  wrapper.findAll('button').find((entry) => entry.text().includes(text))

beforeEach(() => {
  setActivePinia(createPinia())
  useDepartmentsStore().departments = [{ id: 1, name: 'Mitte' }] as never
  Object.assign(useClientConfiguration().configuration, { staff_label: 'Trainer' })
  replace.mockClear()
  vi.mocked(createPdfBlob).mockReset().mockResolvedValue(new Blob(['pdf']))
  vi.mocked(servicesApi.exportAttendanceReport).mockReset().mockResolvedValue({ data: new Blob(['xlsx']) } as never)
  vi.mocked(servicesApi.getAttendanceReport).mockReset().mockResolvedValue({ data: report } as never)
})

describe('attendance report view', () => {
  it('loads twelve months and the same months a year earlier', async () => {
    const wrapper = await mountView()
    expect(calls()).toHaveLength(2)
    expect(calls()[0]!.date_from.endsWith('-01')).toBe(true)
    expect(Number(calls()[0]!.date_from.slice(0, 4)) - Number(calls()[1]!.date_from.slice(0, 4))).toBe(1)
    expect(wrapper.text()).toContain('wie im Vorjahr')
    expect(wrapper.findAll('.month-chart__slot')).toHaveLength(2)
    expect(wrapper.text()).toContain('Mitglieder ohne Trainer')
    expect(wrapper.text()).toContain('Kanal')
  })

  it('still shows the evaluation when the comparison fails', async () => {
    vi.mocked(servicesApi.getAttendanceReport).mockReset()
      .mockResolvedValueOnce({ data: report } as never).mockRejectedValueOnce(new Error('boom'))
    const wrapper = await mountView()
    expect(wrapper.text()).toContain('Teilnahme je Monat')
    expect(wrapper.text()).not.toContain('Vorjahr:')
  })

  it('leads from the note on the overview to the people it is about', async () => {
    const wrapper = await mountView()
    await button(wrapper, 'Eine Person fällt')!.trigger('click')
    expect(wrapper.findAll('tbody tr')).toHaveLength(1)
    expect(wrapper.text()).toContain('Deutlicher Rückgang')
    expect(wrapper.text()).toContain('3× in Folge gefehlt')
    expect(replace).toHaveBeenLastCalledWith({ query: { tab: 'people', show: 'warnings' } })
    expect(calls()).toHaveLength(2)
  })

  it('limits members to a group and drops the group for the team', async () => {
    const wrapper = await mountView({ compare: 'no' })
    await wrapper.findAll('.filters select')[2]!.setValue(7)
    await flushPromises()
    expect(calls().at(-1)).toMatchObject({ group: 7 })
    await wrapper.findAll('.filters select')[1]!.setValue('staff')
    await flushPromises()
    expect(calls().at(-1)).not.toHaveProperty('group')
    expect(calls()).toHaveLength(3)
  })

  it('asks for a custom period only when it is complete and in order', async () => {
    const wrapper = await mountView({ range: 'custom', from: '2026-05-01', to: '2026-03-01', compare: 'no' })
    expect(calls()).toHaveLength(0)
    expect(wrapper.get('[role="alert"]').text()).toContain('Der Beginn muss vor dem Ende liegen')
    await wrapper.findAll('input[type="date"]')[1]!.setValue('2026-06-30')
    await flushPromises()
    expect(calls()).toEqual([{ date_from: '2026-05-01', date_to: '2026-06-30' }])
  })

  it('shows who was there when and opens the record of a person', async () => {
    const wrapper = await mountView({ tab: 'matrix' })
    const cell = wrapper.get('td[data-person="members:2"][data-column="1"]')
    expect(cell.text()).toContain('gefehlt')
    await cell.trigger('click')
    expect(wrapper.get('[role="status"]').text()).toBe('Ben Bald, Mo, 05.10.2026: gefehlt. Funk, Kanal')

    await button(wrapper, 'Bald, Ben')!.trigger('click')
    const sheet = wrapper.get('[role="dialog"]')
    expect(sheet.text()).toContain('1 von 2')
    await button(wrapper, 'Nachweis als PDF')!.trigger('click')
    await flushPromises()
    expect(JSON.stringify(vi.mocked(createPdfBlob).mock.calls[0]![0])).toContain('Teilnahmenachweis')
  })

  it('previews the chosen contents before the download', async () => {
    vi.useFakeTimers()
    try {
      const wrapper = await mountView()
      await button(wrapper, 'PDF erstellen')!.trigger('click')
      await vi.runAllTimersAsync()
      await flushPromises()
      expect(createPdfBlob).toHaveBeenCalledTimes(1)
      await wrapper.get('input[value="matrix"]').setValue(false)
      await wrapper.get('input[value="records"]').setValue(true)
      await vi.runAllTimersAsync()
      expect(createPdfBlob).toHaveBeenCalledTimes(2)
      const text = JSON.stringify(vi.mocked(createPdfBlob).mock.calls[1]![0])
      expect(text).toContain('Teilnahmenachweis')
      expect(text).not.toContain('Wer war wann da')
    } finally {
      vi.useRealTimers()
    }
  })

  it('offers Excel only with the export right', async () => {
    expect(button(await mountView(), 'Excel')).toBeUndefined()
    useAuthStore().user = { is_superuser: false, permissions: ['members.export_member'], department_roles: [] } as unknown as UserInfo
    const wrapper = await mountView({ range: 'lastyear' })
    await button(wrapper, 'Excel')!.trigger('click')
    const year = new Date().getFullYear() - 1
    expect(servicesApi.exportAttendanceReport).toHaveBeenCalledWith({ date_from: `${year}-01-01`, date_to: `${year}-12-31` })
  })

  const slidesUser = (department_id: number) => ({
    is_superuser: false, permissions: [], qualified_permissions: [],
    department_roles: [{ department_id, permissions: ['view_annualreport'], qualified_permissions: ['membership.view_annualreport'] }],
  }) as unknown as UserInfo

  it('offers the slides only where the annual report may be seen', async () => {
    expect(button(await mountView(), 'Folien')).toBeUndefined()
    const departments = useDepartmentsStore()
    departments.departments = [{ id: 1, name: 'Mitte' }, { id: 2, name: 'Nord' }] as never
    useAuthStore().user = slidesUser(2)
    departments.activeDepartmentId = 1
    expect(button(await mountView(), 'Folien')).toBeUndefined()
    departments.activeDepartmentId = null
    const wrapper = await mountView({ range: 'lastyear' })
    await button(wrapper, 'Folien')!.trigger('click')
    expect(wrapper.get('[role="dialog"]').text()).not.toContain('Nord')

    const year = new Date().getFullYear() - 1
    vi.mocked(annualReportApi.createSlides).mockResolvedValueOnce({ data: new Blob(['pptx']) } as never)
    await button(wrapper, 'Herunterladen')!.trigger('click')
    await flushPromises()
    expect(annualReportApi.createSlides).toHaveBeenCalledWith(2, year, null)
    expect(downloadBlob).toHaveBeenCalledWith(expect.any(Blob), `Jahresbericht ${year}.pptx`)
    expect(wrapper.find('[role="dialog"]').exists()).toBe(false)
  })

  it('keeps the choice open when the slides fail', async () => {
    useAuthStore().user = slidesUser(1)
    vi.mocked(annualReportApi.createSlides).mockRejectedValueOnce({ response: { status: 500, data: {} } })
    const wrapper = await mountView()
    await button(wrapper, 'Folien')!.trigger('click')
    await button(wrapper, 'Herunterladen')!.trigger('click')
    await flushPromises()
    expect(wrapper.get('[role="dialog"] [role="alert"]').text()).toContain('Folien konnten nicht erstellt werden')
  })

  it('explains a missing attendance right', async () => {
    vi.mocked(servicesApi.getAttendanceReport).mockRejectedValue({ response: { status: 403, data: {} } })
    const wrapper = await mountView()
    expect(wrapper.text()).toContain('Keine Berechtigung')
    expect(wrapper.find('table').exists()).toBe(false)
    expect(button(wrapper, 'PDF erstellen')).toBeUndefined()
  })
})
