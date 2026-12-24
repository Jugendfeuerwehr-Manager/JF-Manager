export type EvidenceState = 'valid' | 'soon' | 'expired' | 'future' | 'missing'
export type PersonState = 'ready' | 'soon' | 'missing'

/** State of one qualification type for one person. */
export interface EvidenceCell {
  state: EvidenceState
  /** Last valid day; for "expired" the day it ended, for "future" the first valid day. */
  until: string | null
  /** Short name of the higher type that covers this one. */
  via: string
}

export interface EvidenceType { id: number; name: string; short_name: string; is_medical: boolean; expires: boolean }

export interface FunctionPerson { id: number; name: string; state: PersonState; evidence: (EvidenceCell & { type: number })[] }

export interface FunctionRow {
  id: number
  name: string
  needed: number
  available: number
  expiring: number
  /** A medical type is part of the demand, but the account may not see it. */
  provisional: boolean
  types: EvidenceType[]
  people: FunctionPerson[]
}

export interface ReadinessOverview { day: string; medical: boolean; members: number; functions: FunctionRow[]; can_manage: boolean }

export interface FunctionInput { department: number; name: string; needed: number; types: number[] }

export interface EvidenceMatrix {
  day: string
  medical: boolean
  types: EvidenceType[]
  people: { id: number; name: string; cells: Record<string, EvidenceCell> }[]
}

export interface BulkPerson { id: number; name: string; own: boolean; current: EvidenceCell | null }
export interface BulkService { id: number; title: string; date: string; place: string; awards_type: number | null; present: number[] }
export interface BulkCandidates { people: BulkPerson[]; services: BulkService[] }
export interface BulkInput {
  type: number
  date_acquired: string
  date_expires?: string | null
  issued_by: string
  note: string
  people: { member: number; passed: boolean }[]
}

export interface EvidenceSubmission {
  id: number
  member: number
  name: string
  departments: string[]
  type: number
  type_name: string
  date_acquired: string
  submitted_at: string
  is_pdf: boolean
}

export interface OwnEvidence {
  functions: { id: number; name: string; state: PersonState; evidence: (EvidenceCell & { id: number; name: string; is_medical: boolean })[] }[]
  evidence: (EvidenceCell & { id: number; type: number; name: string; is_medical: boolean; acquired: string })[]
  courses: {
    id: number; title: string; date: string; start_time: string; place: string; type: string
    state: string; limited: boolean; free_places: number | null; may_register: boolean; version: number
  }[]
  submissions: { id: number; name: string; date_acquired: string; submitted_at: string; status: 'open' | 'accepted' | 'rejected'; reason: string }[]
  types: { id: number; name: string }[]
}
