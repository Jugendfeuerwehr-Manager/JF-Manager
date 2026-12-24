import { describe, expect, it } from 'vitest'
import type { BatchAsset, ChecklistPoint } from '@/types/equipment'
import { answerOpenChecks, failures, limits, serialResult, serialRow } from '../serialInspection'

const checklist: ChecklistPoint[] = [
  { position: 1, label: 'Sichtprüfung', kind: 'boolean' },
  { position: 2, label: 'Dichtprüfung', kind: 'numeric', unit: 'mbar', max: '1' },
  { position: 3, label: 'Bemerkung', kind: 'text' },
]
const row = () => serialRow({ id: 1, name: 'Maske', number: '101' } as BatchAsset)

describe('serial inspection', () => {
  it('derives the result from the values', () => {
    const entry = row()
    expect(serialResult(entry, checklist)).toBe('open')
    entry.values = { 1: true, 2: '0,4' }
    expect(serialResult(entry, checklist)).toBe('passed')
    entry.values = { 2: '1,6' }
    expect(serialResult(entry, checklist)).toBe('failed')
    expect(failures(entry, checklist)).toEqual(['Dichtprüfung 1,6 mbar, erlaubt ist höchstens 1 mbar'])
  })

  it('fills only unanswered yes/no points', () => {
    const [open, answered, saved] = [row(), row(), row()]
    answered.values = { 1: false }
    saved.saved = true
    answerOpenChecks([open, answered, saved], checklist)
    expect([open.values, answered.values, saved.values]).toEqual([{ 1: true }, { 1: false }, {}])
  })

  it('uses the chosen result without a checklist and names limits', () => {
    const entry = row()
    entry.manual = 'passed'
    expect(serialResult(entry, [])).toBe('passed')
    expect(limits({ position: 1, label: 'x', kind: 'numeric', unit: 'mbar', min: '4.2', max: '6' })).toBe('4,2 bis 6 mbar')
  })
})
