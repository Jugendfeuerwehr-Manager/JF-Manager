/**
 * Plain-language summary of permission codenames for review screens: one line per area with the highest level,
 * instead of a list of technical codenames.
 */

export type RightLevel = 'ansehen' | 'bearbeiten' | 'anlegen & löschen'

export interface RightLine {
  area: string
  level: RightLevel
  /** Codenames behind this line (shown on demand). */
  permissions: string[]
}

const AREAS: { area: string; match: (codename: string) => boolean }[] = [
  { area: 'Mitglieder', match: (p) => /^members\.(view|add|change|delete)_(member|group)$/.test(p) || p === 'members.view_member_contact' },
  { area: 'Nachweise (Lehrgänge, Abzeichen, Prüfungen)', match: (p) => p.startsWith('qualifications.') && !p.includes('qualificationtype') },
  { area: 'Werdegang', match: (p) => /^members\.(view|add|change|delete)_event(type)?$/.test(p) },
  { area: 'Dokumente', match: (p) => p.includes('_attachment') },
  { area: 'Dienstbuch & Anwesenheit', match: (p) => p.startsWith('servicebook.') },
  { area: 'Geräte & PSA', match: (p) => p.startsWith('equipment.') && !p.includes('inspectiontype') },
  { area: 'Kataloge (Prüfarten, Lehrgangsarten)', match: (p) => p.includes('qualificationtype') || p.includes('inspectiontype') },
  { area: 'Export', match: (p) => p.startsWith('members.export') },
]

/** Sensitive rights get their own explicit wording. */
export const SENSITIVE_LABELS: Record<string, string> = {
  'members.view_member_health': 'Gesundheitsdaten ansehen (z. B. G26, Belastungsübung)',
  'members.view_member_sensitive': 'Bankdaten und besonders geschützte Angaben ansehen',
  'departments.can_assign_roles': 'Rollen und Rechte an andere vergeben',
}

export const EQUIPMENT_LEVELS: Record<number, string> = { 1: 'ansehen', 2: 'prüfen', 3: 'verwalten' }

function levelOf(codename: string): RightLevel {
  const action = codename.split('.')[1]?.split('_')[0] ?? ''
  if (action === 'add' || action === 'delete') return 'anlegen & löschen'
  if (action === 'change') return 'bearbeiten'
  return 'ansehen'
}

const ORDER: RightLevel[] = ['ansehen', 'bearbeiten', 'anlegen & löschen']

export function summarizeRights(permissions: string[]): RightLine[] {
  const lines = new Map<string, RightLine>()
  for (const permission of permissions) {
    if (SENSITIVE_LABELS[permission]) continue
    const area = AREAS.find((a) => a.match(permission))?.area ?? 'Sonstiges'
    const line = lines.get(area) ?? { area, level: 'ansehen' as RightLevel, permissions: [] }
    line.permissions.push(permission)
    const level = levelOf(permission)
    if (ORDER.indexOf(level) > ORDER.indexOf(line.level)) line.level = level
    lines.set(area, line)
  }
  return AREAS.map((a) => lines.get(a.area)).concat(lines.get('Sonstiges')).filter((l): l is RightLine => !!l)
}
