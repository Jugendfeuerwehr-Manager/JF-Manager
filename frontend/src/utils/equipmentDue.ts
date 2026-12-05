import type { StatusSeverity } from '@/components/common/StatusBadge.vue'
import type { AssetStatus, DueBucket } from '@/types/equipment'

const DAY = 24 * 60 * 60 * 1000

function parse(value: string) {
  const [y = 1970, m = 1, d = 1] = value.slice(0, 10).split('-').map(Number)
  return new Date(y, m - 1, d)
}

export function daysUntil(value: string, today = new Date()) {
  const start = new Date(today.getFullYear(), today.getMonth(), today.getDate())
  return Math.round((parse(value).getTime() - start.getTime()) / DAY)
}

export function formatDay(value: string | null | undefined) {
  if (!value) return '–'
  return parse(value).toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit', year: 'numeric' })
}

/** So, wie man es im Gerätehaus sagt: „seit 12 Tagen überfällig“, „in 3 Tagen“, „fällig 03/2027“. */
export function dueLabel(value: string, today = new Date()) {
  const days = daysUntil(value, today)
  if (days < -60) {
    const date = parse(value)
    return `überfällig seit ${String(date.getMonth() + 1).padStart(2, '0')}/${date.getFullYear()}`
  }
  if (days < -1) return `seit ${-days} Tagen überfällig`
  if (days === -1) return 'seit gestern überfällig'
  if (days === 0) return 'heute fällig'
  if (days === 1) return 'morgen fällig'
  if (days <= 30) return `in ${days} Tagen`
  const date = parse(value)
  return `fällig ${String(date.getMonth() + 1).padStart(2, '0')}/${date.getFullYear()}`
}

export const bucketSeverity: Record<DueBucket, StatusSeverity> = {
  overdue: 'danger',
  '7': 'warning',
  '30': 'warning',
  '90': 'info',
  later: 'neutral',
}

export const bucketIcon: Record<DueBucket, string> = {
  overdue: 'pi pi-exclamation-circle',
  '7': 'pi pi-clock',
  '30': 'pi pi-clock',
  '90': 'pi pi-calendar',
  later: 'pi pi-calendar',
}

export const statusSeverity: Record<AssetStatus, StatusSeverity> = {
  ready: 'success',
  defect: 'danger',
  workshop: 'warning',
  retired: 'neutral',
}
