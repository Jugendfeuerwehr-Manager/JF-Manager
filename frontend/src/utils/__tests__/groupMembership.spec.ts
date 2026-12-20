import { describe, expect, it } from 'vitest'
import { isRefusal, resolveClear, resolveDrop, resolveRemove, resolveToggle } from '../groupMembership'
import type { Group, Member } from '@/types/members'

const dienst: Group = { id: 1, name: 'Dienstbetrieb', department: 10, allows_multiple: true }
const spange: Group = { id: 2, name: 'Leistungsspange', department: 10, allows_multiple: true }
const blau: Group = { id: 3, name: 'Gruppe Blau', department: 20, allows_multiple: false }
const gelb: Group = { id: 4, name: 'Gruppe Gelb', department: 20, allows_multiple: false }

function member(groups: Group[], departments = [10, 20]): Member {
  return { id: 5, full_name: 'Mia Becker', groups, department_ids: departments } as unknown as Member
}

describe('resolveDrop', () => {
  it('adds where several groups are allowed', () => {
    expect(resolveDrop({ member: member([dienst]), from: dienst, to: spange, shift: false }))
      .toEqual({ add: [2], remove: [], message: 'Mia Becker zu „Leistungsspange“ hinzugefügt.' })
  })

  it('moves with Shift', () => {
    expect(resolveDrop({ member: member([dienst]), from: dienst, to: spange, shift: true }))
      .toEqual({ add: [2], remove: [1], message: 'Mia Becker in „Leistungsspange“ verschoben.' })
  })

  it('always moves where only one group is allowed', () => {
    expect(resolveDrop({ member: member([blau]), from: blau, to: gelb, shift: false }))
      .toMatchObject({ add: [4], remove: [3] })
  })

  it('adds from „Ohne Gruppe“ without removing anything', () => {
    expect(resolveDrop({ member: member([]), from: null, to: blau, shift: false }))
      .toEqual({ add: [3], remove: [], message: 'Mia Becker zu „Gruppe Blau“ hinzugefügt.' })
  })

  it('removes only the source group when dropped on „Ohne Gruppe“', () => {
    expect(resolveDrop({ member: member([dienst, spange]), from: spange, to: null, shift: false }))
      .toMatchObject({ add: [], remove: [2] })
  })

  it('refuses a group of another department and a group the member already has', () => {
    expect(isRefusal(resolveDrop({ member: member([], [10]), from: null, to: blau, shift: false }))).toBe(true)
    expect(isRefusal(resolveDrop({ member: member([dienst, spange]), from: dienst, to: spange, shift: false }))).toBe(true)
  })

  it('does nothing when dropped on its own column', () => {
    expect(resolveDrop({ member: member([dienst]), from: dienst, to: dienst, shift: false })).toBeNull()
  })
})

describe('menu and ✕', () => {
  it('ticks and unticks where several groups are allowed', () => {
    expect(resolveToggle(member([dienst]), spange)).toMatchObject({ add: [2], remove: [] })
    expect(resolveToggle(member([dienst, spange]), spange)).toMatchObject({ add: [], remove: [2] })
  })

  it('switches like a radio button where only one group is allowed', () => {
    expect(resolveToggle(member([blau]), gelb)).toMatchObject({ add: [4], remove: [3] })
  })

  it('✕ leaves only that group, „Ohne Gruppe“ leaves the department', () => {
    expect(resolveRemove(member([dienst, spange]), dienst)).toMatchObject({ remove: [1] })
    expect(resolveClear(member([dienst, blau]), 20)).toMatchObject({ remove: [3] })
    expect(resolveClear(member([dienst]), 20)).toBeNull()
  })
})
