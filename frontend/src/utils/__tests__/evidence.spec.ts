import { describe, expect, it } from 'vitest'
import { addMonths, cellSentence, cellText, demandLabel, personReason } from '@/utils/evidence'

describe('evidence texts', () => {
  it('names the state without relying on colour', () => {
    expect(cellText({ state: 'soon', until: '2027-02-12', via: '' })).toBe('12.02.27')
    expect(cellText({ state: 'expired', until: '2026-12-01', via: '' })).toBe('seit 01.12.26')
    expect(cellText({ state: 'valid', until: null, via: 'GF' })).toBe('über GF')
    expect(cellSentence({ state: 'missing', until: null, via: '' })).toBe('fehlt')
  })

  it('adds months like the server', () => {
    expect(addMonths('2026-12-18', 12)).toBe('2027-12-18')
    expect(addMonths('2027-08-31', 6)).toBe('2028-02-29')
  })

  it('says that a number is provisional only when nobody is missing', () => {
    expect(demandLabel({ needed: 5, available: 4, provisional: true }).label).toBe('Es fehlt eine Person')
    expect(demandLabel({ needed: 5, available: 5, provisional: true }).severity).toBe('warning')
    expect(demandLabel({ needed: 5, available: 5, provisional: false }).label).toBe('Bedarf gedeckt')
  })

  it('explains only what keeps a person back', () => {
    const types = [{ id: 1, name: 'Belastungsübung', short_name: '', is_medical: false, expires: true }, { id: 2, name: 'Lehrgang', short_name: '', is_medical: false, expires: false }]
    const person = { id: 1, name: 'A', state: 'missing' as const, evidence: [{ type: 1, state: 'expired' as const, until: '2026-12-01', via: '' }, { type: 2, state: 'valid' as const, until: null, via: '' }] }
    expect(personReason(person, { types, provisional: false })).toBe('Belastungsübung abgelaufen am 01.12.2026')
  })
})
