import { describe, expect, it } from 'vitest'
import { summarizeRights } from '../rightsSummary'

describe('summarizeRights', () => {
  it('groups codenames into areas with the highest level', () => {
    const lines = summarizeRights([
      'members.view_member',
      'members.change_member',
      'members.view_member_contact',
      'qualifications.view_qualification',
      'qualifications.add_qualification',
      'equipment.view_asset',
    ])
    expect(lines.map((l) => [l.area, l.level])).toEqual([
      ['Mitglieder', 'bearbeiten'],
      ['Nachweise (Lehrgänge, Abzeichen, Prüfungen)', 'anlegen & löschen'],
      ['Geräte & PSA', 'ansehen'],
    ])
  })

  it('keeps sensitive rights out of the plain list', () => {
    const lines = summarizeRights(['members.view_member_health', 'members.view_member'])
    expect(lines).toHaveLength(1)
    expect(lines[0]?.permissions).toEqual(['members.view_member'])
  })

  it('collects unknown codenames under Sonstiges', () => {
    expect(summarizeRights(['foo.view_bar'])[0]?.area).toBe('Sonstiges')
  })
})
