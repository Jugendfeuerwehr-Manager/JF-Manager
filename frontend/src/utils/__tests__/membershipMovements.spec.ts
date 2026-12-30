import { describe, expect, it } from 'vitest'
import { plannedMovements, type MovementFormState } from '@/utils/membershipMovements'

const names = {
  status: (id: number | null) => ({ 1: 'Anwärter', 2: 'Aktiv' })[id ?? 0] ?? '–',
  department: (id: number) => ({ 10: 'JF Mitte', 20: 'JF Nord', 30: 'Einsatz', 40: 'Spielmannszug' })[id] ?? `#${id}`,
  isOperational: (id: number) => id === 30,
  isOther: (id: number) => id === 40,
  today: '2026-12-06'
}

const state = (overrides: Partial<MovementFormState> = {}): MovementFormState => ({
  joined: '2024-03-01',
  left_at: null,
  status: 2,
  departments: [10],
  join_kind: 'joined_new',
  exit_kind: null,
  exit_reason: '',
  ...overrides
})

describe('plannedMovements', () => {
  it('logs the chosen join kind for a new member', () => {
    const [join] = plannedMovements(null, state({ joined: '2026-04-01', join_kind: 'joined_from_kf' }), names)
    expect(join).toMatchObject({
      tone: 'join',
      text: 'Zugang aus Kinderfeuerwehr am 01.04.2026 (JF Mitte)',
      report: 'Jahresmeldung 2026: Zugang aus Kinderfeuerwehr'
    })
  })

  it('logs nothing for a new member without join date', () => {
    expect(plannedMovements(null, state({ joined: null }), names)).toEqual([])
  })

  it('logs nothing when the form is saved unchanged', () => {
    const loaded = state({ left_at: '2026-06-30', exit_kind: 'exit_ea' })
    expect(plannedMovements(loaded, { ...loaded }, names)).toEqual([])
  })

  it('leaves older data without logged movements alone until a kind is chosen', () => {
    const legacy = state({ join_kind: null, left_at: '2025-06-30', exit_kind: null })
    expect(plannedMovements(legacy, { ...legacy }, names)).toEqual([])
    const [join] = plannedMovements(legacy, { ...legacy, join_kind: 'joined_other_org' }, names)
    expect(join?.report).toBe('Jahresmeldung 2024: Zugang aus anderer Organisation')
  })

  it('moves the join to the new date', () => {
    const [join] = plannedMovements(state(), state({ joined: '2023-09-01' }), names)
    expect(join?.text).toBe('Zugang neu am 01.09.2023 (bisher 01.03.2024) (JF Mitte)')
    expect(join?.report).toBe('Jahresmeldung 2023: Zugang neu')
  })

  it('removes the join with the join date', () => {
    const [undo] = plannedMovements(state(), state({ joined: null }), names)
    expect(undo).toMatchObject({ tone: 'undo', report: 'Jahresmeldung 2024: zählt nicht mehr' })
  })

  it('warns about an other exit without reason', () => {
    const [exit] = plannedMovements(state(), state({ left_at: '2026-09-30', exit_kind: 'exit_other' }), names)
    expect(exit?.report).toBe('Jahresmeldung 2026: Abgang sonstige')
    expect(exit?.warning).toBeTruthy()
    const [complete] = plannedMovements(
      state(),
      state({ left_at: '2026-09-30', exit_kind: 'exit_other', exit_reason: 'school' }),
      names
    )
    expect(complete?.text).toBe('Sonstiger Abgang am 30.09.2026, Grund: Belastung durch Schule')
    expect(complete?.warning).toBeUndefined()
  })

  it('ignores a reason for a transfer to the Einsatzabteilung', () => {
    const [exit] = plannedMovements(
      state(),
      state({ left_at: '2026-09-30', exit_kind: 'exit_ea', exit_reason: 'school' }),
      names
    )
    expect(exit?.text).toBe('Übertritt in die Einsatzabteilung am 30.09.2026')
  })

  it('withdraws the leave', () => {
    const left = state({ left_at: '2026-06-30', exit_kind: 'exit_ea' })
    const [undo] = plannedMovements(left, { ...left, left_at: null }, names)
    expect(undo).toMatchObject({ tone: 'undo', report: 'Jahresmeldung 2026: Abgang entfällt' })
  })

  it('counts department moves in both departments and stage changes nowhere', () => {
    const movements = plannedMovements(state(), state({ departments: [20], status: 1 }), names)
    expect(movements.map((movement) => [movement.tone, movement.report])).toEqual([
      ['stage', null],
      ['join', 'Jahresmeldung 2026 JF Nord: Zugang andere Organisation'],
      ['exit', 'Jahresmeldung 2026 JF Mitte: Abgang sonstige']
    ])
    expect(movements[0]?.text).toBe('Stufe Aktiv → Anwärter am 06.12.2026')
  })

  it('counts the move into the Einsatzabteilung without asking for a reason', () => {
    const exit = plannedMovements(state(), state({ departments: [30] }), names).find(({ tone }) => tone === 'exit')
    expect(exit?.report).toBe('Jahresmeldung 2026 JF Mitte: Abgang in die Einsatzabteilung')
    expect(exit?.warning).toBeUndefined()
    const other = plannedMovements(state(), state({ departments: [20, 30] }), names).find(({ tone }) => tone === 'exit')
    expect(other?.report).toBe('Jahresmeldung 2026 JF Mitte: Abgang sonstige')
  })

  it('counts the move into the Einsatzabteilung for a member who stays in the marching band', () => {
    const exitOf = (from: number[], to: number[]) =>
      plannedMovements(state({ departments: from }), state({ departments: to }), names).find(({ tone }) => tone === 'exit')
    expect(exitOf([10, 40], [30, 40])?.report).toBe('Jahresmeldung 2026 JF Mitte: Abgang in die Einsatzabteilung')
    expect(exitOf([10, 40], [40])?.report).toBe('Jahresmeldung 2026 JF Mitte: Abgang sonstige')
    expect(exitOf([30, 40], [30])?.report).toBe('Jahresmeldung 2026 Spielmannszug: Abgang sonstige')
  })

  it('logs no department move for a former member', () => {
    const left = state({ left_at: '2026-06-30', exit_kind: 'exit_ea' })
    expect(plannedMovements(left, { ...left, departments: [20] }, names)).toEqual([])
  })
})
