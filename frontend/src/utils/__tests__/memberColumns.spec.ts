import { describe, expect, it } from 'vitest'
import type { MemberFieldDefinition } from '@/types/members'
import { buildMemberColumns, encodeValues, filterSummary, moveKey, pruneFilters, selectedValues, storableFilters } from '../memberColumns'

const definition = (key: string, field_type: MemberFieldDefinition['field_type'], options: string[] = []) =>
  ({ id: 1, department: null, key, label: key, field_type, options, help_text: '', position: 0, active: true, in_use: true }) as MemberFieldDefinition

const build = (...rights: string[]) =>
  buildMemberColumns({
    statuses: [{ id: 1, name: 'Aktiv', color: '#0a0' }] as never,
    groups: [{ id: 2, name: 'Blau' }, { id: 3, name: 'Rot' }, { id: 4, name: 'Grün' }],
    departments: [],
    showDepartments: false,
    qualificationTypes: [{ id: 9, name: 'Funk' }, { id: 10, name: 'Erste Hilfe' }, { id: 11, name: 'Truppmann' }] as never,
    definitions: [definition('shirt', 'select', ['M, lang', 'L']), definition('schule', 'text')],
    can: (permission) => rights.includes(permission),
  })
const find = (columns: ReturnType<typeof build>, key: string) => columns.find((column) => column.key === key)!

describe('memberColumns', () => {
  it('offers only columns the account may see', () => {
    const keys = build().map((column) => column.key)
    expect(keys).toEqual(expect.arrayContaining(['age', 'group', 'status', 'extra.shirt']))
    for (const key of ['birthday', 'city', 'canSwimm', 'parents', 'qualifications', 'qualification.9']) expect(keys).not.toContain(key)
    expect(build('qualifications.view_qualification').map((column) => column.key)).toContain('qualification.9')
    expect(find(build('members.view_member_birthday'), 'birthday').filter).toBeUndefined()
  })

  it('describes filters in words', () => {
    const columns = build('qualifications.view_qualification')
    const age = find(columns, 'age')
    expect(filterSummary(age, { 'age.min': '10', 'age.max': '14' })).toBe('10 bis 14 Jahre')
    expect(filterSummary(age, { 'age.min': '10' })).toBe('ab 10 Jahre')
    expect(filterSummary(age, { 'age.set': 'false' })).toBe('ohne Angabe')
    expect(filterSummary(find(columns, 'joined'), { 'joined.max': '2024-12-31' })).toBe('bis 31.12.2024')
    expect(filterSummary(find(columns, 'group'), { group: '2,3' })).toBe('Blau, Rot')
    expect(filterSummary(find(columns, 'group'), { group: '2,3,4' })).toBe('3 ausgewählt')
    expect(filterSummary(find(columns, 'qualification.9'), { 'qualification.9': 'missing' })).toBe('fehlt oder abgelaufen')
    expect(filterSummary(age, {})).toBe('')
  })

  it('describes several qualifications in one state', () => {
    const column = find(build('qualifications.view_qualification'), 'qualifications')
    const text = (filters: Record<string, string>) => filterSummary(column, filters)
    expect(text({ qualifications: '9,10' })).toBe('Funk oder Erste Hilfe, gültig')
    expect(text({ qualifications: '9,10', 'qualifications.match': 'all', 'qualifications.state': 'expired' })).toBe('Funk und Erste Hilfe, abgelaufen')
    expect(text({ qualifications: '9,10,11', 'qualifications.state': 'expiring', 'qualifications.days': '60' })).toBe('eine von 3, läuft in 60 Tagen ab')
    expect(text({ 'qualifications.state': 'expiring' })).toBe('eine läuft in 30 Tagen ab')
    expect(text({ 'qualifications.state': 'missing' })).toBe('keine gültige')
    expect(text({})).toBe('')
  })

  it('drops the qualification filter once none of its choices is left', () => {
    const columns = build('qualifications.view_qualification')
    const rest = { 'qualifications.state': 'missing', 'qualifications.match': 'all' }
    expect(pruneFilters(columns, { qualifications: '9,77', ...rest })).toEqual({ qualifications: '9', ...rest })
    expect(pruneFilters(columns, { qualifications: '77', ...rest })).toEqual({})
    expect(pruneFilters(columns, { 'qualifications.state': 'missing' })).toEqual({ 'qualifications.state': 'missing' })
  })

  it('keeps options with commas intact', () => {
    const shirt = find(build(), 'extra.shirt')
    const value = encodeValues(shirt, ['M, lang', 'L'])
    expect(selectedValues(shirt, { 'extra.shirt': value })).toEqual(['M, lang', 'L'])
  })

  it('drops unknown filters and choices', () => {
    expect(pruneFilters(build(), { group: '2,77', status: '77', 'extra.weg': 'x', 'age.min': '9', evil: '1' })).toEqual({ group: '2', 'age.min': '9' })
  })

  it('never offers typed texts for storing', () => {
    expect(storableFilters(build(), { 'extra.schule': 'Mia', 'extra.schule.set': 'true', group: '2' })).toEqual({ 'extra.schule.set': 'true', group: '2' })
  })

  it('moves keys within bounds', () => {
    expect(moveKey(['a', 'b', 'c'], 0, 2)).toEqual(['b', 'c', 'a'])
    expect(moveKey(['a', 'b', 'c'], 2, 0)).toEqual(['c', 'a', 'b'])
    expect(moveKey(['a', 'b'], 0, 2)).toEqual(['a', 'b'])
  })
})
