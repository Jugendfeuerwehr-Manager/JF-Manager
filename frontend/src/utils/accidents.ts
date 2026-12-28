import type { StatusSeverity } from '@/components/common/StatusBadge.vue'
import type { AccidentStatus, AccidentTreatment } from '@/types/accidents'

export const STATUS_LABEL: Record<AccidentStatus, string> = { open: 'Neu', reported: 'Gemeldet', closed: 'Abgeschlossen' }
export const STATUS_SEVERITY: Record<AccidentStatus, StatusSeverity> = { open: 'warning', reported: 'info', closed: 'success' }
export const TREATMENTS: { value: AccidentTreatment; label: string }[] = [
  { value: 'none', label: 'Keine' },
  { value: 'doctor', label: 'Arztpraxis' },
  { value: 'hospital', label: 'Krankenhaus' },
]

/** Value of a `datetime-local` field in local time. */
export function toLocalInput(value: string | Date): string {
  const date = new Date(value)
  return new Date(date.getTime() - date.getTimezoneOffset() * 60_000).toISOString().slice(0, 16)
}
