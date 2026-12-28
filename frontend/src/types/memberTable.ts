/** Columns, filters and named views of the member table (issue #70). */
import type { MemberFieldDefinition } from '@/types/members'

export type QualificationState = 'valid' | 'expiring' | 'expired'

/** State of one qualification type for one member, as sent with `?include=qualifications`. */
export interface MemberQualificationState {
  type: number
  name: string
  state: QualificationState
  date_expires: string | null
  /** Higher qualification that includes this one, if it does not come from an own record. */
  via: string | null
  /** The member has a record of this type itself. */
  held: boolean
}

export interface FilterOption {
  value: string
  label: string
  color?: string
}

/** How a column can be filtered; `presence` adds "Ohne Angabe". */
export type MemberColumnFilter =
  | { kind: 'choice'; options: FilterOption[]; /** Options with commas travel as JSON. */ json?: boolean; presence?: boolean }
  | { kind: 'range'; input: 'number' | 'date'; unit?: string; presence?: boolean }
  | { kind: 'text'; presence?: boolean }
  | { kind: 'boolean' }
  | { kind: 'presence' }
  | { kind: 'qualification' }
  /** Several qualifications in one state. */
  | { kind: 'qualifications'; options: FilterOption[] }

export type MemberColumnGroup = 'Person' | 'Mitgliedschaft' | 'Kontakt' | 'Qualifikationen' | 'Zusatzangaben'

export interface MemberColumn {
  /** Also the name of its filter parameter: `age`, `qualification.12`, `extra.shirt`. */
  key: string
  label: string
  /** Name of the filter where it differs from the column. */
  filterLabel?: string
  group: MemberColumnGroup
  icon: string
  sortField?: string
  /** Label of both sort directions, ascending first. */
  sortLabels?: [string, string]
  filter?: MemberColumnFilter
  /** Optional field of the list endpoint this column needs. */
  include?: 'canSwimm' | 'extra_fields' | 'qualifications'
  definition?: MemberFieldDefinition
}

/** Filter parameters exactly as the API, the URL and saved views hold them. */
export type MemberTableFilters = Record<string, string>

export interface MemberViewData {
  columns?: string[]
  filters?: MemberTableFilters
  sortField?: string
  sortOrder?: 1 | -1
}

export interface SavedMemberView {
  id: number
  view: 'members'
  department: number | null
  name: string
  /** Belongs to the department instead of one account. */
  shared: boolean
  data: MemberViewData
}

export interface SavedMemberViewChanges {
  name?: string
  data?: MemberViewData
  shared?: boolean
}

/** A view as offered in the menu; built-in ones have a word as key, saved ones their id. */
export interface MemberTableView {
  key: string
  name: string
  builtIn: boolean
  shared: boolean
  icon: string
  data: Required<MemberViewData>
}

/** Fields on the phone cards of one level; a department without `value` follows the organisation. */
export interface MemberCardFieldsRow {
  value: string[] | null
  effective: string[]
  editable: boolean
  version: number
}

export interface MemberCardFieldsOverview {
  organization: MemberCardFieldsRow
  departments: (MemberCardFieldsRow & { id: number; name: string })[]
}

export type MemberCardFieldsTarget = 'org' | number
