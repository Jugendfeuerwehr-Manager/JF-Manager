import { describe, expect, it } from 'vitest'
import { DEFAULT_SESSIONS_PER_CELL, monthCells, sessionCapacity, visibleSessionCount } from '../calendarLayout'

describe('calendar cell capacity', () => {
  it('fits more entries into taller cells', () => {
    expect(sessionCapacity(90, 28)).toBe(3)
    expect(sessionCapacity(200, 28)).toBe(6)
  })

  it('always shows at least one entry and caps very tall cells', () => {
    expect(sessionCapacity(10, 28)).toBe(1)
    expect(sessionCapacity(5000, 28)).toBe(12)
  })

  it('falls back to the default without a measurement', () => {
    expect(sessionCapacity(Number.NaN, 28)).toBe(DEFAULT_SESSIONS_PER_CELL)
    expect(sessionCapacity(100, 0)).toBe(DEFAULT_SESSIONS_PER_CELL)
  })

  it('keeps a row for "+N weitere" only when entries overflow', () => {
    expect(visibleSessionCount(3, 3)).toBe(3)
    expect(visibleSessionCount(4, 3)).toBe(2)
    expect(visibleSessionCount(5, 1)).toBe(1)
  })
})

describe('monthCells', () => {
  it('fills whole Monday-based weeks across the year change', () => {
    const cells = monthCells(2027, 0, new Date(2027, 0, 1))
    expect(cells).toHaveLength(35)
    expect(cells[0]).toMatchObject({ iso: '2026-12-28', inMonth: false })
    expect(cells.find((c) => c.isToday)?.iso).toBe('2027-01-01')
    expect(cells.at(-1)?.iso).toBe('2027-01-31')
  })

  it('needs no extra week when the month ends on a Sunday', () => {
    expect(monthCells(2027, 1)).toHaveLength(28)
  })
})
