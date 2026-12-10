import { describe, expect, it } from 'vitest'
import { diffRights, effectiveRights, indexCatalog, rightTitle, toggleRight } from '../permissionMatrix'
import type { PermissionCatalog } from '@/types/permission-catalog'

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
