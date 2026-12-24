/** Registry of the member table's columns and pure helpers for their filters (issue #70). */
import type { Department } from '@/types/departments'
import type { Group, MemberFieldDefinition, Status } from '@/types/members'
import type { QualificationType } from '@/types/qualifications'
import type { FilterOption, MemberColumn, MemberColumnFilter, MemberTableFilters } from '@/types/memberTable'

export interface ColumnContext {
  statuses: Status[]
  groups: Group[]
  departments: Department[]
  showDepartments: boolean
  qualificationTypes: QualificationType[]
  definitions: MemberFieldDefinition[]
  can: (permission: string) => boolean
}

export const NAME_COLUMN: MemberColumn = {
  key: 'name', label: 'Name', group: 'Person', icon: 'pi pi-user', sortField: 'lastname', sortLabels: ['A bis Z', 'Z bis A'],
}

const TEXT_SORT: [string, string] = ['A bis Z', 'Z bis A']
const DATE_SORT: [string, string] = ['älteste zuerst', 'neueste zuerst']
const NUMBER_SORT: [string, string] = ['aufsteigend', 'absteigend']

export const GENDER_OPTIONS: FilterOption[] = [
  { value: 'male', label: 'Männlich' },
  { value: 'female', label: 'Weiblich' },
  { value: 'diverse', label: 'Divers' },
]

export const QUALIFICATION_OPTIONS: FilterOption[] = [
  { value: 'valid', label: 'Vorhanden' },
  { value: 'missing', label: 'Fehlt' },
  { value: 'expiring', label: 'Läuft in 30 Tagen ab' },
  { value: 'expired', label: 'Abgelaufen' },
]

function definitionFilter(definition: MemberFieldDefinition): MemberColumnFilter {
  switch (definition.field_type) {
    case 'checkbox': return { kind: 'boolean' }
    case 'number': return { kind: 'range', input: 'number', presence: true }
    case 'date': return { kind: 'range', input: 'date', presence: true }
    case 'select':
      return { kind: 'choice', json: true, presence: true, options: definition.options.map((value) => ({ value, label: value })) }
    default: return { kind: 'text', presence: true }
  }
}

function definitionSort(definition: MemberFieldDefinition): [string, string] {
  if (definition.field_type === 'number') return NUMBER_SORT
  if (definition.field_type === 'date') return DATE_SORT
  if (definition.field_type === 'checkbox') return ['Nein zuerst', 'Ja zuerst']
  return TEXT_SORT
}

/** All columns this account can show, in the order of the column picker (without the fixed name). */
export function buildMemberColumns(context: ColumnContext): MemberColumn[] {
  const { can } = context
  const byId = (items: { id: number; name: string; color?: string }[]) =>
    items.map(({ id, name, color }) => ({ value: String(id), label: name, color }))
  const contact = can('members.view_member_contact')

  const columns: (MemberColumn | false)[] = [
    { key: 'age', label: 'Alter', group: 'Person', icon: 'pi pi-clock', sortField: 'age', sortLabels: ['jüngste zuerst', 'älteste zuerst'], filter: { kind: 'range', input: 'number', unit: 'Jahre', presence: true } },
    can('members.view_member_birthday') && { key: 'birthday', label: 'Geburtstag', group: 'Person', icon: 'pi pi-gift', sortField: 'birthday', sortLabels: DATE_SORT },
    { key: 'gender', label: 'Geschlecht', group: 'Person', icon: 'pi pi-user', sortField: 'gender', sortLabels: TEXT_SORT, filter: { kind: 'choice', options: GENDER_OPTIONS, presence: true } },
    can('members.view_member_sensitive') && { key: 'canSwimm', label: 'Kann schwimmen', group: 'Person', icon: 'pi pi-check-circle', include: 'canSwimm', filter: { kind: 'boolean' } },
    { key: 'group', label: 'Gruppen', group: 'Mitgliedschaft', icon: 'pi pi-users', sortField: 'group', sortLabels: TEXT_SORT, filter: { kind: 'choice', options: byId(context.groups), presence: true } },
    { key: 'status', label: 'Status', group: 'Mitgliedschaft', icon: 'pi pi-tag', sortField: 'status', sortLabels: TEXT_SORT, filter: { kind: 'choice', options: byId(context.statuses), presence: true } },
    context.showDepartments && { key: 'departments', label: 'Abteilungen', group: 'Mitgliedschaft', icon: 'pi pi-building', filter: { kind: 'choice', options: byId(context.departments) } },
    { key: 'joined', label: 'Eintritt', group: 'Mitgliedschaft', icon: 'pi pi-sign-in', sortField: 'joined', sortLabels: DATE_SORT, filter: { kind: 'range', input: 'date', presence: true } },
    { key: 'left_at', label: 'Austritt', group: 'Mitgliedschaft', icon: 'pi pi-sign-out', sortField: 'left_at', sortLabels: DATE_SORT, filter: { kind: 'range', input: 'date', presence: true } },
    contact && { key: 'mobile', label: 'Mobil', group: 'Kontakt', icon: 'pi pi-mobile', filter: { kind: 'presence' } },
    contact && { key: 'phone', label: 'Telefon', group: 'Kontakt', icon: 'pi pi-phone', filter: { kind: 'presence' } },
    contact && { key: 'email', label: 'E-Mail', group: 'Kontakt', icon: 'pi pi-envelope', filter: { kind: 'presence' } },
    contact && { key: 'city', label: 'Ort', group: 'Kontakt', icon: 'pi pi-map-marker', sortField: 'city', sortLabels: TEXT_SORT, filter: { kind: 'text', presence: true } },
    can('members.view_parent') && { key: 'parents', label: 'Eltern', group: 'Kontakt', icon: 'pi pi-users', filter: { kind: 'presence' } },
  ]
  if (can('qualifications.view_qualification')) {
    columns.push({ key: 'qualifications', label: 'Alle Qualifikationen', group: 'Qualifikationen', icon: 'pi pi-verified', include: 'qualifications', filter: { kind: 'presence' } })
    for (const type of context.qualificationTypes) {
      columns.push({ key: `qualification.${type.id}`, label: type.name, group: 'Qualifikationen', icon: 'pi pi-verified', include: 'qualifications', filter: { kind: 'qualification' } })
    }
  }
  for (const definition of context.definitions) {
    columns.push({
      key: `extra.${definition.key}`, label: definition.label, group: 'Zusatzangaben', icon: 'pi pi-list', include: 'extra_fields',
      sortField: `extra.${definition.key}`, sortLabels: definitionSort(definition), filter: definitionFilter(definition), definition,
    })
  }
  return columns.filter((column): column is MemberColumn => column !== false)
}

// ── Filters ──────────────────────────────────────────────────────────────

const OPERATIONS = ['', '.min', '.max', '.set'] as const

export function filterKeys(column: MemberColumn): string[] {
  return column.filter ? OPERATIONS.map((operation) => column.key + operation) : []
}

export function isFiltered(column: MemberColumn, filters: MemberTableFilters): boolean {
  return filterKeys(column).some((key) => filters[key])
}

/** Selected values of a choice filter. */
export function selectedValues(column: MemberColumn, filters: MemberTableFilters): string[] {
  const value = filters[column.key]
  if (!value || column.filter?.kind !== 'choice') return []
  if (!column.filter.json) return value.split(',')
  try {
    const parsed: unknown = JSON.parse(value)
    return Array.isArray(parsed) ? parsed.map(String) : []
  } catch {
    return []
  }
}

export function encodeValues(column: MemberColumn, values: string[]): string {
  if (!values.length) return ''
  return column.filter?.kind === 'choice' && column.filter.json ? JSON.stringify(values) : values.join(',')
}

export function clearFilter(column: MemberColumn, filters: MemberTableFilters): MemberTableFilters {
  const keys = new Set(filterKeys(column))
  return Object.fromEntries(Object.entries(filters).filter(([key]) => !keys.has(key)))
}

export function formatIsoDate(value: string | null | undefined): string {
  const [year, month, day] = (value ?? '').slice(0, 10).split('-')
  return year && month && day ? `${day}.${month}.${year}` : ''
}

/** Short text for the filter chip, e.g. "10 bis 14 Jahre"; '' when the column is not filtered. */
export function filterSummary(column: MemberColumn, filters: MemberTableFilters): string {
  const filter = column.filter
  if (!filter) return ''
  const present = filters[`${column.key}.set`]
  if (present) return present === 'true' ? 'vorhanden' : 'ohne Angabe'
  const value = filters[column.key]
  if (filter.kind === 'range') {
    const show = (raw: string | undefined) => (raw && filter.input === 'date' ? formatIsoDate(raw) : raw)
    const min = show(filters[`${column.key}.min`])
    const max = show(filters[`${column.key}.max`])
    if (!min && !max) return ''
    const range = min && max ? (min === max ? min : `${min} bis ${max}`) : min ? `ab ${min}` : `bis ${max}`
    return filter.unit ? `${range} ${filter.unit}` : range
  }
  if (!value) return ''
  if (filter.kind === 'boolean') return value === 'true' ? 'Ja' : 'Nein'
  if (filter.kind === 'qualification') return QUALIFICATION_OPTIONS.find((option) => option.value === value)?.label ?? value
  if (filter.kind === 'choice') {
    const labels = selectedValues(column, filters).map((entry) => filter.options.find((option) => option.value === entry)?.label ?? entry)
    return labels.length > 2 ? `${labels.length} ausgewählt` : labels.join(', ')
  }
  return `„${value}“`
}

/** Drop filters no available column knows, and choices that no longer exist (e.g. another department's groups). */
export function pruneFilters(columns: MemberColumn[], filters: MemberTableFilters): MemberTableFilters {
  const result: MemberTableFilters = {}
  for (const column of columns) {
    for (const key of filterKeys(column)) {
      const value = filters[key]
      if (!value) continue
      if (key !== column.key || column.filter?.kind !== 'choice') {
        result[key] = value
        continue
      }
      const options = new Set(column.filter.options.map((option) => option.value))
      const kept = encodeValues(column, selectedValues(column, filters).filter((entry) => options.has(entry)))
      if (kept) result[key] = kept
    }
  }
  return result
}

/** Without typed texts: they may contain names and are never stored (UX-02.3). */
export function storableFilters(columns: MemberColumn[], filters: MemberTableFilters): MemberTableFilters {
  const texts = new Set(columns.filter((column) => column.filter?.kind === 'text').map((column) => column.key))
  return Object.fromEntries(Object.entries(filters).filter(([key]) => !texts.has(key)))
}

/** Move one entry; returns the same list when nothing changes. */
export function moveKey(keys: string[], from: number, to: number): string[] {
  if (from === to || from < 0 || to < 0 || from >= keys.length || to >= keys.length) return keys
  const result = [...keys]
  result.splice(to, 0, ...result.splice(from, 1))
  return result
}
