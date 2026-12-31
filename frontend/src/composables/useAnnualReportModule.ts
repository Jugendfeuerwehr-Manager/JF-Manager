import { computed } from 'vue'
import { useClientConfiguration } from '@/composables/useClientConfiguration'
import { useDepartmentsStore } from '@/stores/departments'
import { REPORT_CATEGORY_LABELS, type ReportCategory } from '@/types/servicebook'

/** Whether the annual report (Jahresmeldung) is in use, and for which departments it matters. */
export function useAnnualReportModule() {
  const { configuration } = useClientConfiguration()
  const enabled = computed(() => configuration.annual_report_enabled)

  /** Einsatzabteilung and marching band report nothing; null is a service for the whole organisation. */
  function appliesTo(departmentId: number | null): boolean {
    if (!enabled.value) return false
    const kind = useDepartmentsStore().departments.find((department) => department.id === departmentId)?.org_kind ?? 'JF'
    return kind === 'JF' || kind === 'KF'
  }

  /** Short text for a service, empty while nobody has decided. */
  function describe(category: ReportCategory | '' | undefined): string {
    if (!category) return ''
    return category === 'not_counted' ? 'Zählt nicht in der Statistik' : `Statistik: ${REPORT_CATEGORY_LABELS[category]}`
  }

  return { enabled, appliesTo, describe }
}
