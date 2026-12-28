import { describe, expect, it } from 'vitest'
import { applyLevel, diffRights, effectiveRights, indexCatalog, levelOf, levelsOf, rightsAt, rightTitle, toggleRight } from '../permissionMatrix'
import type { RoleExplanation } from '@/types/role-assignments'
import type { PermissionAction, PermissionCatalog } from '@/types/permission-catalog'

const right = (name: string, label: string, needs: string[] = []) => ({
  name, action: 'view' as const, label, allows: label, not_allows: '', needs, sensitive: false,
})
const catalog: PermissionCatalog = {
  areas: [{
    key: 'members', label: 'Mitglieder', technical: false,
    objects: [{
      key: 'members.member', label: 'Mitglieder', what: '',
      rights: [
        right('members.view_member', 'Ansehen'),
        right('members.change_member', 'Ändern', ['members.view_member']),
        right('members.export_member', 'Exportieren', ['members.view_member']),
      ],
    }],
  }],
}
const index = indexCatalog(catalog)

describe('permission matrix helpers', () => {
  it('adds what a right needs when switching it on', () => {
    expect([...toggleRight([], 'members.change_member', true, index)].sort()).toEqual(['members.change_member', 'members.view_member'])
  })

  it('removes dependent rights when switching a needed right off', () => {
    const selected = ['members.view_member', 'members.change_member', 'members.export_member']
    expect([...toggleRight(selected, 'members.view_member', false, index)]).toEqual([])
  })

  it('keeps unknown rights untouched', () => {
    expect([...toggleRight(['legacy.custom'], 'members.view_member', true, index)].sort()).toEqual(['legacy.custom', 'members.view_member'])
  })

  it('names rights in plain language and diffs selections', () => {
    expect(rightTitle('members.export_member', index)).toBe('Mitglieder · Exportieren')
    expect(rightTitle('legacy.custom', index)).toBe('legacy.custom')
    expect(diffRights(['a', 'b'], ['b', 'c'])).toEqual({ added: ['c'], removed: ['a'] })
  })

  it('collects the source of every right per area', () => {
    const result = effectiveRights([
      { kind: 'role', role: 'Betreuer', template_id: 1, department_id: 3, department: 'Nord', sources: [], permissions: ['members.view_member'] },
      { kind: 'individual', role: 'Einzelrechte', template_id: null, department_id: 3, department: 'Nord', sources: [], permissions: ['members.view_member'] },
      { kind: 'role', role: 'Jugendwart', template_id: 2, department_id: null, department: 'Organisation', sources: [], permissions: ['members.view_member'] },
    ])
    expect(result.superuser).toBe(false)
    expect(result.rights.get('members.view_member')?.get(3)).toEqual(['Betreuer', 'Einzelrechte'])
    expect(result.rights.get('members.view_member')?.get('org')).toEqual(['Jugendwart'])
  })
})

describe('levels per object', () => {
  const NAMES: [string, PermissionAction, string[]][] = [
    ['view', 'view', []], ['add', 'add', ['m.view']], ['change', 'change', ['m.view']], ['delete', 'delete', ['m.view']], ['health', 'extra', ['m.view']],
  ]
  const rights = NAMES.map(([name, action, needs]) => ({ name: `m.${name}`, action, label: name, allows: '', not_allows: '', needs, sensitive: false }))
  const levels = indexCatalog({ areas: [{ key: 'm', label: 'M', technical: false, objects: [{ key: 'm', label: 'M', what: '', rights }] }] })

  it('recognises each level and calls everything else an own selection', () => {
    expect(levelOf(rights, [])).toBe('none')
    expect(levelOf(rights, ['m.view'])).toBe('view')
    expect(levelOf(rights, ['m.view', 'm.add', 'm.change'])).toBe('edit')
    expect(levelOf(rights, ['m.view', 'm.add', 'm.change', 'm.delete'])).toBe('all')
    expect(levelOf(rights, ['m.view', 'm.change'])).toBe('custom')
    // Extra rights are shown on their own and do not change the level.
    expect(levelOf(rights, ['m.view', 'm.health'])).toBe('view')
  })

  it('offers only levels that make a difference', () => {
    expect(levelsOf(rights)).toEqual(['none', 'view', 'edit', 'all'])
    expect(levelsOf(rights.filter(entry => entry.action === 'view'))).toEqual(['none', 'view'])
    expect(levelOf(rights.filter(entry => entry.action !== 'add'), ['m.view', 'm.change'])).toBe('edit')
  })

  it('keeps extra rights when lowering a level, except for "none"', () => {
    const all = rights.map(entry => entry.name)
    expect([...applyLevel(all, rights, 'view', levels)].sort()).toEqual(['m.health', 'm.view'])
    expect([...applyLevel([...all, 'other.view'], rights, 'none', levels)]).toEqual(['other.view'])
  })

  it('adds up the rights of a place with those of the whole organisation', () => {
    const row = (role: string, department_id: number | null, permissions: string[], kind: RoleExplanation['kind'] = 'role'): RoleExplanation =>
      ({ kind, role, template_id: 1, department_id, department: '', sources: [], permissions })
    const rows = [row('Betreuer', 1, ['m.view']), row('Jugendwart', null, ['m.view', 'm.change']), row('Einzelrechte', 1, ['m.health'], 'individual'), row('Gerätewart', 2, ['m.delete'])]
    expect(Object.fromEntries(rightsAt(rows, 1))).toEqual({ 'm.view': ['Betreuer', 'Jugendwart'], 'm.change': ['Jugendwart'], 'm.health': ['Ausnahme'] })
    expect([...rightsAt(rows, null).keys()]).toEqual(['m.view', 'm.change'])
  })
})
