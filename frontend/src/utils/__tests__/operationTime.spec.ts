import { describe, expect, it } from 'vitest'
import { clockAfter, toClock } from '../operationTime'

const local = (day: number, hour: number, minute: number) => new Date(2026, 11, day, hour, minute).toISOString()

describe('operationTime', () => {
  it('stays on the day of the alarm and moves past midnight to the next day', () => {
    expect(clockAfter(local(23, 18, 42), '18:47')).toBe(local(23, 18, 47))
    expect(clockAfter(local(23, 23, 40), '01:10')).toBe(local(24, 1, 10))
  })

  it('accepts a time slightly before the reference as a correction', () => {
    expect(clockAfter(local(23, 18, 42), '18:30')).toBe(local(23, 18, 30))
  })

  it('returns nothing for an empty field', () => {
    expect(clockAfter(local(23, 18, 42), '')).toBeNull()
    expect(toClock(null)).toBe('')
    expect(toClock(local(23, 8, 5))).toBe('08:05')
  })
})
