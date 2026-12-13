import { describe, expect, it } from 'vitest'
import { formatTime, fromLocalInput, toLocalInput } from '../operations'

describe('operation time helpers', () => {
  it('round-trips datetime-local values', () => {
    const local = toLocalInput('2026-12-13T10:05:00Z')
    expect(local).toMatch(/^2026-12-13T\d{2}:05$/)
    expect(new Date(fromLocalInput(local)!).toISOString()).toBe('2026-12-13T10:05:00.000Z')
  })

  it('handles empty values', () => {
    expect(toLocalInput(null)).toBe('')
    expect(fromLocalInput('')).toBeNull()
    expect(formatTime(undefined)).toBe('')
  })
})
