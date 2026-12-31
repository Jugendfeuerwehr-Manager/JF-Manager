/**
 * Servicebook TypeScript Type Definitions
 *
 * Models for managing services (Dienste) and attendance tracking
 */
import type { NewServiceAudienceInput } from './staffAudience'

// ============================================================================
// Enums and Constants
// ============================================================================

/**
 * Attendance state enum matching Django model choices
 */
export enum AttendanceState {
  PRESENT = 'A', // Anwesend
  EXCUSED = 'E', // Entschuldigt
  ABSENT = 'F', // Fehlt
}

/**
 * Human-readable labels for attendance states: the single source for every
 * attendance view (UX-04.1).
 */
export const AttendanceStateLabels: Record<AttendanceState, string> = {
  [AttendanceState.PRESENT]: 'Anwesend',
  [AttendanceState.EXCUSED]: 'Entschuldigt',
  [AttendanceState.ABSENT]: 'Fehlt',
}

/**
 * Color mappings for attendance states (PrimeVue severity)
 */
export const AttendanceStateColors: Record<AttendanceState, string> = {
  [AttendanceState.PRESENT]: 'success',
  [AttendanceState.EXCUSED]: 'warn',
  [AttendanceState.ABSENT]: 'danger',
}

/** How a service counts in the annual report (Jahresmeldung) of the Deutsche Jugendfeuerwehr. */
export type ReportCategory =
  | 'technical' | 'competition' | 'games' | 'other_group' | 'sport' | 'first_aid' | 'misc' | 'day_event' | 'not_counted'

export const REPORT_CATEGORY_GROUPS: { label: string; options: { value: ReportCategory; label: string }[] }[] = [
  { label: 'Gruppenabend', options: [
    { value: 'technical', label: 'Feuerwehrtechnische Ausbildung' },
    { value: 'competition', label: 'Wettbewerbstraining' },
    { value: 'games', label: 'Spiele und Kreatives' },
    { value: 'other_group', label: 'Mit anderem Verein oder Gruppe' },
    { value: 'sport', label: 'Sport' },
    { value: 'first_aid', label: 'Erste Hilfe und Prävention' },
    { value: 'misc', label: 'Sonstiges' },
  ] },
  { label: 'Kein Gruppenabend', options: [
    { value: 'day_event', label: 'Tages- oder Sonderveranstaltung' },
    { value: 'not_counted', label: 'Zählt nicht mit' },
  ] },
]

export const REPORT_CATEGORY_LABELS = Object.fromEntries(
  REPORT_CATEGORY_GROUPS.flatMap((group) => group.options.map(({ value, label }) => [value, label]))
) as Record<ReportCategory, string>

/** Yes/no questions of the portal that one service can answer with yes. */
export const REPORT_TOPIC_LABELS = {
  community: 'Gemeinschaftsleben, z. B. Umzug oder Christbaumaktion',
  external_education: 'Externe Bildungsveranstaltung',
  internal_education: 'Interne Bildungsveranstaltung',
  international: 'Internationale Jugendarbeit',
  environment: 'Natur / Umweltschutz',
  recruiting: 'Aktive Mitgliederwerbung',
  schools: 'An Schule oder Kindergarten',
  youth_flame: 'Jugendflamme',
  national_competition: 'Bundeswettbewerb',
  achievement_badge: 'Leistungsspange',
  ctif: 'CTIF',
  state_competition: 'Landesspezifischer Wettbewerb',
} as const

export type ReportTopic = keyof typeof REPORT_TOPIC_LABELS

// ============================================================================
// Core Models
// ============================================================================

/**
 * Operations Manager (simplified user model)
 */
export interface OperationsManager {
  id: number
  username: string
  full_name: string
  email: string
}

/**
 * Attendance Summary Statistics
 */
export interface AttendanceSummary {
  present: number
  excused: number
  absent: number
  total: number
}

/**
 * Service List Item (lightweight for list views)
 */
export interface Service {
  /** Hidden from everybody but selected staff and planners (issue #57). */
  restricted?: boolean
  id: number
  start: string // ISO datetime
  end: string // ISO datetime
  place: string | null
  topic: string | null
  department?: number | null
  training_status?: import('./training').TrainingStatus | null
  training_session?: number | null
  operations_manager: OperationsManager[]
  attendance_summary: AttendanceSummary
  has_events: boolean
  /** Empty: nobody decided yet how it counts in the annual report. */
  report_category?: ReportCategory | ''
  report_topics?: ReportTopic[]
}

/**
 * Attendee with Status (for service detail view)
 */
export interface AttendeeWithStatus {
  id: number
  name: string
  lastname: string
  full_name: string
  state: AttendanceState | null
  attendance_id?: number
}

/**
 * Service Detail (full information including attendees)
 */
export interface ServiceDetail {
  /** Hidden from everybody but selected staff and planners (issue #57). */
  restricted?: boolean
  id: number
  start: string
  end: string
  place: string | null
  topic: string | null
  description: string | null
  events: string | null // Special occurrences
  department?: number | null
  training_status?: import('./training').TrainingStatus | null
  training_session?: number | null
  operations_manager: OperationsManager[]
  attendance_summary: AttendanceSummary
  attendees_with_status: AttendeeWithStatus[]
  has_events: boolean
  duration_minutes: number | null
  /** Feedback for parents can be written in the attendance (issue #58). */
  can_write_parent_notes?: boolean
  report_category?: ReportCategory | ''
  report_topics?: ReportTopic[]
}

/**
 * Service Create/Update Payload
 */
export interface ServiceFormData extends NewServiceAudienceInput {
  start: string
  end: string
  place?: string
  topic?: string
  description?: string
  events?: string
  department?: number | null
  operations_manager_ids?: number[]
  report_category?: ReportCategory | ''
  report_topics?: ReportTopic[]
  /** Create only: also publish the exercise in the training calendar. */
  create_training_session?: boolean
}

/**
 * Attendance Record
 */
export interface Attendance {
  id: number
  person: number
  person_name: string
  person_details: {
    id: number
    name: string
    lastname: string
    full_name: string
  } | null
  service: number
  service_topic: string | null
  service_date: string
  state: AttendanceState | null
  state_display: string
}

/**
 * Attendance Create Payload
 */
export interface AttendanceCreate {
  person: number
  service: number
  state: AttendanceState
}

/**
 * Bulk Attendance Update Item
 */
export interface BulkAttendanceItem {
  person_id: number
  state: AttendanceState | null
}

/**
 * Bulk Attendance Update Payload
 */
export interface BulkAttendanceUpdate {
  service: number
  attendances: BulkAttendanceItem[]
}

/**
 * Bulk Attendance Update Response
 */
export interface BulkAttendanceUpdateResult {
  created: number
  updated: number
  total: number
}

// ============================================================================
// Statistics & Charts
// ============================================================================

/**
 * Attendance Chart Data (for visualization)
 */
export interface AttendanceChartData {
  service_labels: string[]
  service_dates: string[]
  attendance_data: {
    A: number[] // Present
    E: number[] // Excused
    F: number[] // Absent
  }
}

/**
 * Service Attendance Summary (detailed endpoint response)
 */
export interface ServiceAttendanceSummaryResponse {
  summary: AttendanceSummary
  attendees: AttendeeWithStatus[]
}

// ============================================================================
// API Response Types
// ============================================================================

/**
 * Paginated Response for Services
 */
export interface PaginatedResponse<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

// ============================================================================
// Filter & Query Types
// ============================================================================

/**
 * Service List Query Parameters
 */
export interface ServiceListParams {
  limit?: number
  offset?: number
  ordering?: string
  search?: string
  topic?: string
  place?: string
  operations_manager?: number
  start?: string
  end?: string
  start__gte?: string
  start__lte?: string
  end__gte?: string
  end__lte?: string
  department?: number
  /** Only services the annual report of this year looks at. */
  report_year?: number
}

/**
 * Attendance List Query Parameters
 */
export interface AttendanceListParams {
  page?: number
  page_size?: number
  ordering?: string
  search?: string
  person?: number
  service?: number
  state?: AttendanceState
}

/**
 * Member Attendance Query Parameters
 */
export interface MemberAttendanceParams {
  member_id: number
  limit?: number
}

/**
 * Member Attendance Response
 */
export interface MemberAttendanceResponse {
  attendances: Attendance[]
  summary: AttendanceSummary
}

// ============================================================================
// UI Helper Types
// ============================================================================

/**
 * Service Filter Form Data
 */
export interface ServiceFilters {
  search?: string
  topic?: string
  place?: string
  operations_manager?: number
  dateFrom?: Date | null
  dateTo?: Date | null
}

/**
 * Attendance Button State (for UI)
 */
export interface AttendanceButtonState {
  memberId: number
  currentState: AttendanceState | null
  loading: boolean
  error: string | null
}

export interface AttendanceBoardPerson {
  id: number
  full_name: string
  state: AttendanceState | null
  /** Same person as a staff account (member rows) or member record (staff rows), PORTAL-04.4. */
  linked_staff_id?: number | null
  linked_member_id?: number | null
  /** Staff rows: planned answer (issue #57), never the reason. */
  response?: 'yes' | 'no' | null
}

export interface AttendanceBoard {
  members: AttendanceBoardPerson[]
  staff: AttendanceBoardPerson[]
}

export type AttendanceWarning = 'low_rate' | 'declining' | 'missed_in_a_row'

export interface AttendanceCounts {
  present: number
  excused: number
  absent: number
  recorded: number
}

/** One person in the attendance evaluation; rates are percent of recorded entries. */
export interface AttendanceReportPerson extends AttendanceCounts {
  id: number
  full_name: string
  /** "Nachname, Vorname", the order of the lists. */
  list_name: string
  /** Today's groups; always empty for staff. */
  groups: string[]
  /** One character per service in the order of `services.items`: A, E, F or - without an entry. */
  entries: string
  rate: number | null
  hours: number
  /** Rate per month, aligned with the group's months; null without entries. */
  months: (number | null)[]
  trend: { previous: number; recent: number; delta: number } | null
  missed_in_a_row: number
  warnings: AttendanceWarning[]
}

/** Rate of one place, group or department. */
export interface AttendanceBreakdown extends AttendanceCounts {
  id: number | string | null
  name: string
  rate: number | null
}

export interface AttendanceReportGroup {
  summary: AttendanceCounts & { rate: number | null; hours: number; people: number; with_warnings: number }
  months: (AttendanceCounts & { month: string; rate: number | null })[]
  /** Counts per service in the order of `services.items`. */
  services: { present: number; recorded: number }[]
  places: AttendanceBreakdown[]
  groups: AttendanceBreakdown[]
  departments: AttendanceBreakdown[]
  people: AttendanceReportPerson[]
}

export interface AttendanceReportService {
  id: number
  /** ISO datetime in local time */
  start: string
  hours: number
  topic: string
  place: string
  department: number | null
  /** Hidden from everybody but selected staff; masked in every file that leaves the app. */
  restricted: boolean
}

export interface AttendanceReportParams {
  date_from: string
  date_to: string
  /** Limits the members, never the staff. */
  group?: number
}

export interface AttendanceReport {
  period: { date_from: string; date_to: string }
  /** Groups to choose from, independent of the current choice. */
  groups: { id: number; name: string }[]
  services: { count: number; hours: number; items: AttendanceReportService[] }
  thresholds: { low_rate: number; low_rate_min_records: number; decline_points: number; missed_in_a_row: number }
  members: AttendanceReportGroup
  staff: AttendanceReportGroup
}

/**
 * PART-02: registrations next to attendance and the mobile overview.
 */
export type RegistrationState =
  | 'expected'
  | 'no_response'
  | 'registered'
  | 'waitlisted'
  | 'applied'
  | 'assigned'
  | 'not_selected'
  | 'cancelled'

export interface RegistrationSession {
  id: number
  mode: string
  max_participants: number | null
  deadlines: {
    registration_closes_at: string | null
    cancellation_closes_at: string | null
  }
}

export interface RegistrationCounts {
  expected: number
  registered: number
  cancelled: number
  waitlisted: number
  applied: number
  assigned: number
  no_response: number
  conflicts: number
  recorded: number
  guests: number
  /** Members recorded through their linked staff account; left out of all other counters. */
  counted_as_staff?: number
}

export interface RegistrationPerson {
  member_id: number
  name: string
  group: string | null
  state: RegistrationState | null
  waitlist_position: number | null
  reason_category: string | null
  /** Only delivered to responsible staff. */
  reason_note: string | null
  source: string | null
  at: string | null
  late: boolean
  conflict: boolean
  /** false = guest outside the target group. */
  in_target: boolean
  attendance: AttendanceState | null
  /** Recorded as staff through the linked account (PORTAL-04.4): neither open nor counted here. */
  counted_as_staff?: boolean
  /** Answers as staff, so not expected as a participant (issue #57). */
  asked_as_staff?: boolean
}

export interface ServiceRegistrations {
  session: RegistrationSession | null
  counts: RegistrationCounts
  people: RegistrationPerson[]
}

export type ApplyExcusedSkipReason = 'has_attendance' | 'not_cancelled' | 'counted_as_staff'

export interface ApplyExcusedPerson {
  member_id: number
  name: string
}

export interface ApplyExcusedPreview {
  apply: ApplyExcusedPerson[]
  skipped: Array<ApplyExcusedPerson & { reason: ApplyExcusedSkipReason }>
  applied: number
}

/** The same for staff who declined; everybody without an entry is taken over. */
export interface ApplyExcusedStaff {
  apply: Array<{ user_id: number; name: string }>
  skipped: Array<{ user_id: number; name: string; reason: 'has_attendance' | 'counted_as_member' }>
  applied: number
}

export interface ServiceOverviewCard {
  /** Hidden from everybody but selected staff and planners (issue #57). */
  restricted?: boolean
  id: number
  date: string
  start: string
  end: string
  topic: string | null
  department: number | null
  groups: string[]
  session_id: number | null
  mode: string | null
  counts: { expected: number; cancelled: number; recorded: number; total: number }
}

export interface ServiceOverview {
  today: ServiceOverviewCard[]
  upcoming: ServiceOverviewCard[]
  open: ServiceOverviewCard[]
}
