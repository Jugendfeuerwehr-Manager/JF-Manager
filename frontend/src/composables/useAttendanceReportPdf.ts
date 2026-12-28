import { useClientConfiguration } from '@/composables/useClientConfiguration'
import { useAttendanceReportStore } from '@/stores/attendanceReport'
import { useDepartmentsStore } from '@/stores/departments'
import type { AttendanceReportPerson } from '@/types/servicebook'
import type { ReportPeople } from '@/utils/attendanceReport'
import { buildAttendanceReportPdf, type ReportPdfSection } from '@/utils/attendanceReportPdf'
import { createPdfBlob, loadPdfTheme } from '@/utils/pdfTheme'
import { periodTitle } from '@/utils/reportPeriod'

export interface ReportPdfRequest {
  people: ReportPeople
  sections?: ReportPdfSection[]
  /** Only the record of this person. */
  person?: AttendanceReportPerson
}

/** Turns the evaluation on screen into a PDF with the name, logo and terms of the organisation. */
export function useAttendanceReportPdf() {
  const store = useAttendanceReportStore()
  const departmentsStore = useDepartmentsStore()
  const { configuration } = useClientConfiguration()

  function pdfFilename(person?: AttendanceReportPerson): string {
    const period = store.report ? ` ${periodTitle(store.report.period)}` : ''
    const name = person ? `Teilnahmenachweis ${person.full_name}` : 'Anwesenheit'
    return `${`${name}${period}`.replace(/[\\/:*?"<>|]+/g, ' ')}.pdf`
  }

  async function createPdf({ people, sections = [], person }: ReportPdfRequest): Promise<Blob> {
    const report = store.report
    if (!report) throw new Error('Es ist keine Auswertung geladen.')
    await store.fetchBranding()
    return createPdfBlob(
      buildAttendanceReportPdf({
        report,
        previous: store.previous,
        people,
        sections,
        person,
        theme: await loadPdfTheme(store.branding),
        labels: { members: configuration.member_label, staff: configuration.staff_label },
        departments: departmentsStore.departments,
        group: store.params?.group ? report.groups.find((group) => group.id === store.params?.group)?.name : undefined,
      }),
    )
  }

  return { createPdf, pdfFilename }
}
