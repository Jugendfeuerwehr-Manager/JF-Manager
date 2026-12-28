import type { BatchAsset, ChecklistPoint } from '@/types/equipment'
import { checkPoint, requiredPoints } from '@/utils/inspectionChecks'

export type SerialResult = 'open' | 'passed' | 'failed'
export interface SerialRow {
  asset: BatchAsset
  values: Record<number, string | boolean>
  /** Only for check types without a checklist: chosen by hand */
  manual: SerialResult
  notes: string
  saved: boolean
  error: string
}

export const serialRow = (asset: BatchAsset): SerialRow => ({ asset, values: {}, manual: 'open', notes: '', saved: false, error: '' })

/** The result follows from the values: one bad value fails the piece, all good values pass it. */
export function serialResult(row: SerialRow, checklist: ChecklistPoint[]): SerialResult {
  const required = requiredPoints(checklist)
  if (!required.length) return row.manual
  const checks = required.map((point) => checkPoint(point, row.values[point.position]))
  if (checks.includes(false)) return 'failed'
  return checks.includes(null) ? 'open' : 'passed'
}

export function limits(point: ChecklistPoint): string {
  if (point.kind !== 'numeric') return ''
  const unit = point.unit ? ` ${point.unit}` : ''
  const [min, max] = [point.min, point.max].map((value) => (value ?? '').toString().replace('.', ','))
  if (min && max) return `${min} bis ${max}${unit}`
  if (max) return `höchstens ${max}${unit}`
  return min ? `mindestens ${min}${unit}` : (point.unit ?? '')
}

/** What was wrong, e.g. "Dichtprüfung 1,6 mbar, erlaubt ist höchstens 1 mbar". */
export function failures(row: SerialRow, checklist: ChecklistPoint[]): string[] {
  return requiredPoints(checklist)
    .filter((point) => checkPoint(point, row.values[point.position]) === false)
    .map((point) =>
      point.kind === 'boolean' ? `${point.label}: nein` : `${point.label} ${row.values[point.position]}${point.unit ? ` ${point.unit}` : ''}, erlaubt ist ${limits(point)}`,
    )
}

/** Set every unanswered yes/no point to yes; measured numbers are never filled in. */
export function answerOpenChecks(rows: SerialRow[], checklist: ChecklistPoint[]): void {
  for (const row of rows)
    for (const point of checklist)
      if (!row.saved && point.kind === 'boolean' && row.values[point.position] === undefined) row.values[point.position] = true
}
