import type { CatalogArea, CatalogObject, CatalogRight, PermissionAction, PermissionCatalog } from '@/types/permission-catalog'
import type { RoleExplanation } from '@/types/role-assignments'

export interface IndexedRight {
  right: CatalogRight
  object: CatalogObject
  area: CatalogArea
}

/** Every catalogued right by its full name, e.g. members.view_member. */
export function indexCatalog(catalog: PermissionCatalog | null): Map<string, IndexedRight> {
  const index = new Map<string, IndexedRight>()
  if (!catalog) return index
  for (const area of catalog.areas) {
    for (const object of area.objects) {
      for (const right of object.rights) index.set(right.name, { right, object, area })
    }
  }
  return index
}

/** Short German name of a right, e.g. "Mitglieder · Kontaktdaten". Unknown names stay technical. */
export function rightTitle(name: string, index: Map<string, IndexedRight>): string {
  const entry = index.get(name)
  if (!entry) return name
  return `${entry.object.label} · ${entry.right.label}`
}

/**
 * Switch one right on or off and keep the selection consistent:
 * switching on adds what the right needs, switching off removes what needs it.
 */
export function toggleRight(selected: Iterable<string>, name: string, on: boolean, index: Map<string, IndexedRight>): Set<string> {
  const next = new Set(selected)
  if (on) {
    const pending = [name]
    while (pending.length) {
      const current = pending.pop()!
      if (next.has(current)) continue
      next.add(current)
      for (const need of index.get(current)?.right.needs ?? []) if (index.has(need)) pending.push(need)
    }
    return next
  }
  const pending = [name]
  while (pending.length) {
    const current = pending.pop()!
    if (!next.delete(current)) continue
    for (const candidate of next) {
      if (index.get(candidate)?.right.needs.includes(current)) pending.push(candidate)
    }
  }
  return next
}

export function diffRights(before: Iterable<string>, after: Iterable<string>) {
  const start = new Set(before)
  const end = new Set(after)
  return {
    added: [...end].filter(name => !start.has(name)).sort(),
    removed: [...start].filter(name => !end.has(name)).sort(),
  }
}

export const ORGANIZATION = 'org'
export type AreaKey = typeof ORGANIZATION | number

/** Where each right comes from: right name -> area -> role names (or "Einzelrechte"). */
export function effectiveRights(rows: RoleExplanation[]): { superuser: boolean; rights: Map<string, Map<AreaKey, string[]>> } {
  const rights = new Map<string, Map<AreaKey, string[]>>()
  let superuser = false
  for (const row of rows) {
    if (row.kind === 'superuser' || row.permissions.includes('*')) { superuser = true; continue }
    const area: AreaKey = row.department_id ?? ORGANIZATION
    for (const name of row.permissions) {
      const areas = rights.get(name) ?? new Map<AreaKey, string[]>()
      const sources = areas.get(area) ?? []
      if (!sources.includes(row.role)) sources.push(row.role)
      areas.set(area, sources)
      rights.set(name, areas)
    }
  }
  return { superuser, rights }
}

export function roleCellKey(templateId: number, departmentId: number | null): string {
  return `${templateId}:${departmentId ?? ORGANIZATION}`
}

/**
 * How far the rights for one object reach. Each level includes the previous one:
 * view, edit (add and change), all (delete, too). "custom" is any other combination.
 */
export type RightsLevel = 'none' | 'view' | 'edit' | 'all'
export type SelectedLevel = RightsLevel | 'custom'

export const LEVEL_LABELS: Record<SelectedLevel, string> = {
  none: 'Nichts',
  view: 'Ansehen',
  edit: 'Bearbeiten',
  all: 'Alles',
  custom: 'Eigene Auswahl',
}

const LEVEL_ACTIONS: Record<RightsLevel, PermissionAction[]> = {
  none: [],
  view: ['view'],
  edit: ['view', 'add', 'change'],
  all: ['view', 'add', 'change', 'delete'],
}

function levelNames(rights: CatalogRight[], level: RightsLevel): string[] {
  return rights.filter(right => LEVEL_ACTIONS[level].includes(right.action)).map(right => right.name)
}

/** The levels that differ for this object; something that cannot be deleted has no "all". */
export function levelsOf(rights: CatalogRight[]): RightsLevel[] {
  const levels: RightsLevel[] = ['none']
  if (rights.some(right => right.action === 'view')) levels.push('view')
  if (rights.some(right => right.action === 'add' || right.action === 'change')) levels.push('edit')
  if (rights.some(right => right.action === 'delete')) levels.push('all')
  return levels
}

export function levelOf(rights: CatalogRight[], selected: Iterable<string>): SelectedLevel {
  const chosen = new Set(selected)
  const active = rights.filter(right => right.action !== 'extra' && chosen.has(right.name)).length
  const match = levelsOf(rights).find(level => {
    const names = levelNames(rights, level)
    return names.length === active && names.every(name => chosen.has(name))
  })
  return match ?? 'custom'
}

/** Set an object to a level. "none" also removes the extra rights of the object. */
export function applyLevel(selected: Iterable<string>, rights: CatalogRight[], level: RightsLevel, index: Map<string, IndexedRight>): Set<string> {
  const wanted = new Set(levelNames(rights, level))
  let next = new Set(selected)
  for (const right of rights) {
    const drop = right.action === 'extra' ? level === 'none' : !wanted.has(right.name)
    if (drop && next.has(right.name)) next = toggleRight(next, right.name, false, index)
  }
  for (const name of wanted) next = toggleRight(next, name, true, index)
  return next
}

/** Rights that count in one place: those given there and those of the whole organisation. */
export function rightsAt(rows: RoleExplanation[], departmentId: number | null): Map<string, string[]> {
  const rights = new Map<string, string[]>()
  for (const row of rows) {
    if (row.kind === 'superuser') continue
    if (row.department_id !== null && row.department_id !== departmentId) continue
    for (const name of row.permissions) {
      const sources = rights.get(name) ?? []
      const source = row.kind === 'individual' ? 'Ausnahme' : row.role
      if (!sources.includes(source)) sources.push(source)
      rights.set(name, sources)
    }
  }
  return rights
}
