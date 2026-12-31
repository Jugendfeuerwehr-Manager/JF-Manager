/** Services a staff account is asked for, the answers, and the calendar subscription (issue #57). */
import type { ReasonCategory } from '@/api/participation'
import type { TrainingStatus } from './training'

export type DutyAnswer = 'yes' | 'no'
export type DutyState = DutyAnswer | 'open'

export interface Duty {
  id: number
  title: string
  date: string
  start_time: string
  end_time: string
  place: string
  department: { id: number, name: string } | null
  session_status: TrainingStatus
  /** Hidden from everybody who was not selected and does not plan the service. */
  restricted: boolean
  service_id: number | null
  state: DutyState
  reason_category: ReasonCategory
  reason_note: string
  late: boolean
  version: number
  closes_at: string
  overdue: boolean
  may_answer: boolean
  reason_required: boolean
}

export interface DutyCounts { yes: number, no: number, open: number, total: number }

export interface DutyDetail extends Duty {
  public_note: string
  description: string
  counts: DutyCounts
  /** Only for accounts that may open the exercise; everybody else sees the numbers. */
  people: Array<{ id: number, name: string, state: DutyState }> | null
  may_open_plan: boolean
}

/** A service that still needs the own answer as a linked member (not as staff). */
export interface OpenMemberSession {
  id: number
  title: string
  date: string
  start_time: string
  end_time: string
  place: string
  /** End of registration; null means until the service starts. */
  closes_at: string | null
}

export interface DutyList { duties: Duty[], member_open: OpenMemberSession[], open_count: number }

export interface DutyAnswerInput {
  state: DutyAnswer
  reason_category?: ReasonCategory
  reason_note?: string
  version?: number | null
}

// ── The planners' view ────────────────────────────────────────────────────
export interface StaffResponsePerson {
  user_id: number
  name: string
  state: DutyState
  late: boolean
  source: 'self' | 'staff' | null
  responded_at: string | null
  version: number
  reason_category: ReasonCategory
  reason_note: string | null
}

export interface StaffResponses {
  /** Whether staff are asked at all for this service. */
  request: boolean
  closes_at: string
  requested_at: string | null
  restricted: boolean
  can_manage: boolean
  counts: DutyCounts
  people: StaffResponsePerson[]
}

// ── Calendar subscription (CAL-01) ────────────────────────────────────────
/** Also an address of a department; those say who created them. */
export interface CalendarSubscription {
  id: number
  name: string
  created_at: string
  last_used_at: string | null
  created_by_name?: string | null
}

export interface CalendarOverview {
  enabled: boolean
  max: number
  unused_days: number
  subscriptions: CalendarSubscription[]
}

/** The address is part of the answer only once, right after creating the subscription. */
export interface CreatedCalendarSubscription extends CalendarSubscription { url: string }
