import { describe, expect, it } from 'vitest'
import { checkPoint, parseDecimal } from '../inspectionChecks'

const pressure = { position: 1, label: 'Schließdruck', kind: 'numeric' as const, unit: 'mbar', min: '1', max: '3.9' }

describe('checkPoint', () => {
  it('accepts decimal comma and checks the range', () => {
    expect(checkPoint(pressure, '2,9')).toBe(true)
    expect(checkPoint(pressure, '4,5')).toBe(false)
    expect(checkPoint(pressure, '0.9')).toBe(false)
  })

  it('treats empty as not judged and garbage as wrong', () => {
    expect(checkPoint(pressure, '')).toBeNull()
    expect(checkPoint(pressure, 'abc')).toBe(false)
  })

  it('yes/no and free text', () => {
    expect(checkPoint({ position: 2, label: 'Sicht', kind: 'boolean' }, true)).toBe(true)
    expect(checkPoint({ position: 2, label: 'Sicht', kind: 'boolean' }, false)).toBe(false)
    expect(checkPoint({ position: 3, label: 'Notiz', kind: 'text' }, 'ok')).toBeNull()
  })

  it('negative ranges (mask leak test)', () => {
    expect(checkPoint({ position: 1, label: 'Dichtprüfung', kind: 'numeric', min: '-10', max: '-9' }, '-9,5')).toBe(true)
    expect(parseDecimal('-9,5')).toBe(-9.5)
  })
})
