/**
 * TypeScript types for membership movements (joins, stage changes, exits).
 */
import type { PaginatedResponse } from './common'
import type { StatusCategory } from './members'

export type JoinKind = 'joined_new' | 'joined_other_org' | 'joined_from_kf'
export type ExitKind = 'exit_ea' | 'exit_other'
export type MovementKind = JoinKind | ExitKind | 'stage_changed'

/** Kind of a department; moving from the youth into an `EA` counts as an exit into the Einsatzabteilung. */
export type OrgKind = 'JF' | 'KF' | 'EA' | 'SO'

export type ExitReason =
  | 'relocation'
  | 'lost_interest'
  | 'school'
  | 'vocational_training'
  | 'expelled'
  | 'no_transfer_ea'

export const JOIN_KIND_LABELS: Record<JoinKind, string> = {
  joined_new: 'Zugang neu',
  joined_other_org: 'Zugang aus anderer Organisation',
  joined_from_kf: 'Zugang aus Kinderfeuerwehr'
}

/** How join and leave date of a member count in the annual report (member detail). */
export interface MemberMovement {
  /** null: the join date has no logged join (older data), the report counts it as "neu" */
  join_kind: JoinKind | null
  exit_kind: ExitKind | null
  exit_reason: ExitReason | ''
}

export const STATUS_CATEGORY_LABELS: Record<StatusCategory, string> = {
  applicant: 'Antrag',
  trial: 'Probezeit / Anwärter',
  active: 'Aktiv',
  passive: 'Passiv',
  left: 'Ausgetreten',
  transferred: 'Übergetreten'
}

export const EXIT_KIND_LABELS: Record<ExitKind, string> = {
  exit_ea: 'Übertritt in die Einsatzabteilung',
  exit_other: 'Sonstiger Abgang'
}

export const EXIT_REASON_LABELS: Record<ExitReason, string> = {
  relocation: 'Wohnortwechsel',
  lost_interest: 'Interesse an JF verloren',
  school: 'Belastung durch Schule',
  vocational_training: 'Berufsausbildung',
  expelled: 'Verweis bzw. Ausschluss aus der JF',
  no_transfer_ea: 'Möchte keine Übernahme in EA'
}

export interface MembershipEvent {
  id: number
  member: number
  department: number | null
  department_name: string | null
  date: string
  kind: MovementKind
  kind_label: string
  exit_reason: ExitReason | ''
  exit_reason_label: string
  from_status_name: string | null
  to_status_name: string | null
  note: string
  /** Who recorded the movement; null for imported or older entries. */
  created_by_name: string | null
  created_at: string
}

export interface MembershipEventCorrection {
  date?: string
  kind?: MovementKind
  exit_reason?: ExitReason | ''
  note?: string
}

export interface MembershipEventListParams {
  member?: number
  department?: number
  kind?: MovementKind
  date__year?: number
  limit?: number
  offset?: number
}

export type MembershipEventPage = PaginatedResponse<MembershipEvent>

export interface LeavePayload {
  /** null withdraws the leave */
  left_at: string | null
  status_id?: number
  kind?: ExitKind
  exit_reason?: ExitReason | ''
}

// ── DJF annual report ───────────────────────────────────────────────────────

export interface GenderCounts {
  m: number
  w: number
  d: number
  total: number
}

export interface ReportRow extends GenderCounts {
  key: string
  label: string
}

export interface ReportCheck {
  rule: string
  ok: boolean
  message: string
}

export interface ReportWarning {
  member: number
  name: string
  message: string
}

/** What was entered by hand. Saving sends only the changed parts. */
export interface ReportManual {
  supervisors?: GenderCounts
  under_27?: GenderCounts | null
  /** null takes the value back, so the services decide again */
  answers?: Record<string, boolean | null>
  counts?: Record<string, number | null>
  /** Own numbers for the slides; the portal does not ask for them. */
  activities?: { label: string; value: number }[]
}

/** A yes/no question of the portal; ``value`` null means nobody answered it yet. */
export interface ReportAnswer {
  key: string
  label: string
  /** How many services answer it with yes; null if no service can. */
  services: number | null
  computed: true | null
  manual: boolean | null
  value: boolean | null
}

export interface ReportCount {
  key: string
  label: string
  computed: number | null
  manual: number | null
  value: number | null
}

export interface ReportOpen {
  services: number
  activities: number
  activity_counts: number
  supervisors: number
  under_27: number
}

/** One member behind a movement row of the annual report. */
export interface MovementTraceLine {
  member: number
  name: string
  gender: 'm' | 'w' | 'd'
  date: string
  /** id of the logged movement; null when the report counted a bare join or leave date */
  event: number | null
  source: 'event' | 'implicit'
  exit_reason: ExitReason | ''
  /** An exit that is a move into another department, not a leave. */
  transfer?: boolean
}

export interface AnnualReportData {
  year: number
  reference_date: string
  organisation: { name: string; djf_org_id: string; org_kind: OrgKind; founded_on: string | null }
  members: GenderCounts
  previous: GenderCounts & { source: 'snapshot' | 'computed' }
  movements: ReportRow[]
  /** Only while preparing: finalized reports keep the numbers, not the names. */
  movement_details?: Record<string, MovementTraceLine[]>
  exit_reasons: { key: ExitReason; label: string; total: number }[]
  age: ReportRow[]
  checks: ReportCheck[]
  ok: boolean
  warnings: ReportWarning[]
  approximated_ages: number
  suggestions: { supervisors: number; services: number }
  manual: ReportManual
  /** Missing in reports finalized before the activities were counted. */
  activities?: ReportAnswer[]
  activity_counts?: ReportCount[]
  open?: ReportOpen
}

export interface AnnualReportResponse {
  state: 'draft' | 'final'
  finalized_at?: string | null
  data: AnnualReportData
  /** Members under 27 per Einsatzabteilung; empty without the right to read them there. */
  under_27_suggestions?: (GenderCounts & { department: number; name: string })[]
}

export interface StatisticsProfile {
  id: number
  department: number
  djf_org_id: string
  org_kind: OrgKind
  founded_on: string | null
  include_status_categories: ('trial' | 'active' | 'passive')[]
}
