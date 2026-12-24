/** Exercises per day cell when the cell height is unknown (tests, phones, growing rows). */
export const DEFAULT_SESSIONS_PER_CELL = 3
const MAX_SESSIONS_PER_CELL = 12

/**
 * How many entries fit into a day cell of fixed height (UX-09): large screens give
 * each day more room, so more exercises are listed before "+N weitere".
 */
export function sessionCapacity(availablePx: number, entryPx: number, gapPx = 2): number {
  if (!Number.isFinite(availablePx) || !Number.isFinite(entryPx) || entryPx <= 0) return DEFAULT_SESSIONS_PER_CELL
  const fit = Math.floor((availablePx + gapPx) / (entryPx + gapPx))
  return Math.max(1, Math.min(MAX_SESSIONS_PER_CELL, fit))
}

/** Entries shown in a cell: all when they fit, otherwise one row is kept for "+N weitere". */
export function visibleSessionCount(total: number, capacity: number): number {
  if (total <= capacity) return total
  return Math.max(1, capacity - 1)
}

export interface MonthCell {
  iso: string
  day: number
  date: Date
  inMonth: boolean
  isToday: boolean
  isWeekend: boolean
}

export function toIsoDate(date: Date): string {
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${date.getFullYear()}-${month}-${day}`
}

/**
 * Days of a month in whole Monday-based weeks (month is 0-based). Only the last week is
 * completed, so a month needs no empty sixth row and fits a notebook screen.
 */
export function monthCells(year: number, month: number, today = new Date()): MonthCell[] {
  const leading = (new Date(year, month, 1).getDay() + 6) % 7
  const daysInMonth = new Date(year, month + 1, 0).getDate()
  const total = Math.ceil((leading + daysInMonth) / 7) * 7
  const todayIso = toIsoDate(today)
  return Array.from({ length: total }, (_, index) => {
    const date = new Date(year, month, 1 - leading + index)
    const iso = toIsoDate(date)
    const weekday = date.getDay()
    return {
      iso,
      day: date.getDate(),
      date,
      inMonth: date.getMonth() === month,
      isToday: iso === todayIso,
      isWeekend: weekday === 0 || weekday === 6,
    }
  })
}

export function monthLabel(year: number, month: number): string {
  return new Date(year, month, 1).toLocaleDateString('de-DE', { month: 'long', year: 'numeric' })
}
