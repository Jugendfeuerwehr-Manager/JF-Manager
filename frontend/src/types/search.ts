export interface SearchReference {
  kind: string
  id: number
}

export interface SearchDepartment {
  /** null: the record belongs to no department and opens in "Alle Abteilungen" */
  id: number | null
  name: string
  color?: string
}

export interface SearchResult extends SearchReference {
  module: string
  title: string
  subtitle: string
  icon: string
  to: string
  exact_code: boolean
  departments: SearchDepartment[]
  /** Set if the record lies outside the active department: switch there before opening. */
  open_in: SearchDepartment | null
}

export interface SearchKind {
  kind: string
  module: string
  label: string
}

export interface SearchGroup {
  kind: string
  label: string
  current_module: boolean
  has_more: boolean
  results: SearchResult[]
}

export interface SearchResponse {
  kinds: SearchKind[]
  groups: SearchGroup[]
  other_departments: { has_more: boolean; results: SearchResult[] }
}

export interface RecentResponse {
  kinds: SearchKind[]
  results: SearchResult[]
}

export interface CodeResponse {
  results: SearchResult[]
}

export interface SearchAction {
  key: string
  label: string
  icon: string
  to: string | null
  href: string | null
}

export interface SearchPreview extends SearchResult {
  label: string
  facts: { label: string; value: string }[]
  actions: SearchAction[]
}

export interface SearchRequest {
  query: string
  module: string
  kind: string
  department: number | null
}

/** A page or a shortcut to a form; known to the browser, found without a request. */
export interface SearchShortcut {
  label: string
  description: string
  icon: string
  to: string
  module: string
}

/** One selectable row of the search window. */
export type SearchEntry =
  | { key: string; type: 'record'; result: SearchResult }
  | { key: string; type: 'shortcut'; shortcut: SearchShortcut }

export interface SearchSection {
  key: string
  label: string
  hint: string
  entries: SearchEntry[]
}
