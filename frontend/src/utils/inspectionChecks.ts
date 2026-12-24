import type { ChecklistPoint } from '@/types/equipment'

/** "2,9" / "2.9" → 2.9; empty or not a number → null. */
export function parseDecimal(value: unknown): number | null {
  if (value === null || value === undefined) return null
  const text = String(value).trim().replace(',', '.')
  if (!text) return null
  const number = Number(text)
  return Number.isFinite(number) ? number : null
}

/** Points that must be filled in for "passed"; free text never blocks (same rule as the server). */
export function requiredPoints(checklist: ChecklistPoint[]): ChecklistPoint[] {
  return checklist.filter((point) => point.kind === 'numeric' || point.kind === 'boolean')
}

/**
 * Live check of one measured value against its template, same rule as the server:
 * numbers within min/max, yes/no must be "yes"; null = not judged (empty or free text).
 */
export function checkPoint(point: ChecklistPoint, value: string | boolean | undefined): boolean | null {
  if (value === undefined || value === '') return null
  if (point.kind === 'boolean') return value === true
  if (point.kind !== 'numeric') return null
  const number = parseDecimal(value)
  if (number === null) return false
  const min = parseDecimal(point.min)
  const max = parseDecimal(point.max)
  return (min === null || number >= min) && (max === null || number <= max)
}
