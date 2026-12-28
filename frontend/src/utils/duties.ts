import type { StatusSeverity } from '@/components/common/StatusBadge.vue'
import type { ReasonCategory } from '@/api/participation'
import type { Duty, DutyCounts, DutyState } from '@/types/duties'
import { formatDay, formatTimeRange } from '@/utils/portalSessions'

export const DUTY_REASONS: Array<{ value: Exclude<ReasonCategory, ''>, label: string }> = [
  { value: 'krankheit', label: 'Krankheit' },
  { value: 'schule_beruf', label: 'Schule/Beruf' },
  { value: 'urlaub', label: 'Urlaub' },
  { value: 'familie', label: 'Familie' },
  { value: 'sonstiges', label: 'Sonstiges' },
]

export const dutyReasonLabel = (value: ReasonCategory) => DUTY_REASONS.find(reason => reason.value === value)?.label ?? ''

export function dutyStateMeta(state: DutyState): { label: string, severity: StatusSeverity, icon: string } {
  if (state === 'yes') return { label: 'Zugesagt', severity: 'success', icon: 'pi pi-check-circle' }
  if (state === 'no') return { label: 'Abgesagt', severity: 'danger', icon: 'pi pi-times-circle' }
  return { label: 'Rückmeldung offen', severity: 'warning', icon: 'pi pi-question-circle' }
}

export function dutyWhen(duty: Pick<Duty, 'date' | 'start_time' | 'end_time'>): string {
  const time = formatTimeRange(duty.start_time, duty.end_time)
  return [formatDay(duty.date), time && `${time} Uhr`].filter(Boolean).join(' · ')
}

export const countsText = (counts: DutyCounts) => `${counts.yes} zugesagt · ${counts.no} abgesagt · ${counts.open} offen`

export const openAnswersText = (count: number) => (count === 1 ? '1 Rückmeldung offen' : `${count} Rückmeldungen offen`)

/** "3 Tage", "1 Tag", "2 Std." for a reminder given in hours. */
export function hoursLabel(hours: number): string {
  if (hours < 24 || hours % 24) return `${hours} Std.`
  const days = hours / 24
  return days === 1 ? '1 Tag' : `${days} Tage`
}

export function remindersText(hours: number[], before: string): string {
  if (!hours.length) return 'keine'
  return `${hours.map(hoursLabel).join(', ')} ${before}`
}

export const RESTRICTED_LABEL = 'Nur für Ausgewählte'
