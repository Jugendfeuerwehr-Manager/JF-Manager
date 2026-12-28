import { describe, expect, it } from 'vitest'
import type { ReportSchema } from '@/types/operations'
import { answerText, missingRequired, visibleElements, withAnswer } from '../reportSchema'

const schema: ReportSchema = {
  elements: [
    { id: 'a', key: 'personen', type: 'choice', label: 'Personen in Gefahr?', options: ['Nein', 'Gerettet'], required: true },
    { id: 'b', key: 'verletzt', type: 'yesno', label: 'Verletzt?', visible_if: { field: 'personen', equals: 'Gerettet' } },
    { id: 'c', key: 'anzahl', type: 'number', label: 'Wie viele?', unit: 'Personen', required: true, visible_if: { field: 'verletzt', equals: 'Ja' } },
    { id: 'd', type: 'hint', label: 'Hinweis' },
  ],
}

describe('reportSchema', () => {
  it('hides questions whose condition is hidden itself', () => {
    const ids = (answers: Record<string, string>) => visibleElements(schema, answers).map((element) => element.id)
    expect(ids({ personen: 'Gerettet', verletzt: 'Ja' })).toEqual(['a', 'b', 'c', 'd'])
    expect(ids({ personen: 'Nein', verletzt: 'Ja' })).toEqual(['a', 'd'])
  })

  it('names only visible required questions without an answer; zero is an answer', () => {
    expect(missingRequired(schema, {})).toEqual(['Personen in Gefahr?'])
    expect(missingRequired(schema, { personen: 'Gerettet', verletzt: 'Ja' })).toEqual(['Wie viele?'])
    expect(missingRequired(schema, { personen: 'Gerettet', verletzt: 'Ja', anzahl: 0 })).toEqual([])
  })

  it('matches one of several chosen answers and drops empty ones', () => {
    const multi: ReportSchema = { elements: [{ id: 'm', key: 'mittel', type: 'multi', label: 'Mittel', options: ['Wasser', 'Schaum'] }, { id: 'l', key: 'liter', type: 'number', label: 'Wasser', visible_if: { field: 'mittel', equals: 'Wasser' } }] }
    expect(visibleElements(multi, { mittel: ['Schaum', 'Wasser'] })).toHaveLength(2)
    expect(withAnswer({ mittel: ['Wasser'], liter: 5 }, 'mittel', [])).toEqual({ liter: 5 })
    expect(answerText({ id: 'l', type: 'number', label: 'Wasser', unit: 'l' }, 600)).toBe('600 l')
  })
})
