import apiClient from './index'

export interface PortalPerson {
  id: number
  relation: 'self' | 'child'
  first_name: string
  last_name: string
  /** Only present when the birthday is released. */
  age?: number
}

export interface PortalParentContact {
  first_name: string, last_name: string, street: string, zip_code: string, city: string
  phone: string, mobile: string, email: string, email2: string
}

export interface PortalMe {
  /** Portal accounts only: whether "Meine Nachweise" is switched on. */
  can_hand_in_evidence?: boolean
  account: { first_name: string, last_name: string, email: string }
  people: PortalPerson[]
  parent?: PortalParentContact | null
  /** Own area of linked staff accounts only (`/my/`). */
  link?: { id: number, member_id: number | null, parent_id: number | null }
  can_edit?: { member: boolean, parent: boolean }
  evidence_notice?: string
}

export interface PortalPersonData {
  id: number
  relation: 'self' | 'child'
  categories: string[]
  contact: { first_name: string, last_name: string, street: string, zip_code: string, city: string, phone: string, mobile: string, email: string }
  birthday?: string
  age?: number
  group?: { groups: string[], departments: string[] }
  membership?: { status: string, joined: string | null }
  identity?: { card_number: string }
  swimming?: { can_swim: boolean }
  qualifications?: { type: string, acquired: string | null, expires: string | null, valid: boolean }[]
  special_tasks?: { task: string, start: string | null, end: string | null }[]
  equipment?: { item: string, variant: string, quantity: number }[]
  other_parents?: { name: string, phone: string, mobile: string }[]
  /** Own record of a linked staff account: qualifications kept at the account (E10). */
  account_qualifications?: { type: string, acquired: string | null, expires: string | null, valid: boolean }[]
}

export interface InvitationInfo {
  email: string
  kind: 'parent' | 'member'
  expires_at: string
}

export interface AcceptInvitationPayload {
  token: string
  password: string
  password_confirm: string
  privacy_accepted: boolean
  photo_internal?: boolean
  photo_public?: boolean
}

export type PortalRegistrationState =
  'expected' | 'no_response' | 'registered' | 'waitlisted' | 'applied' | 'assigned' | 'not_selected' | 'cancelled'
export type PortalMode = 'opt_out' | 'opt_in' | 'assignment'
export type PortalReason = 'krankheit' | 'schule_beruf' | 'urlaub' | 'familie' | 'sonstiges'
export type PortalTarget = 'registered' | 'cancelled' | 'applied' | 'withdrawn'

export interface PortalPosition { id: number, label: string, max: number, free: number, suits: boolean }

export interface PortalBlocked { code: string, detail: string, reasons: string[] }

export interface PortalSessionItem {
  id: number
  title: string
  date: string
  start_time: string | null
  end_time: string | null
  place: string
  session_status: 'published' | 'cancelled'
  mode: PortalMode
  public_note: string
  state: PortalRegistrationState
  waitlist_position: number | null
  reason_category: PortalReason | ''
  version: number
  late: boolean
  /** Requirement lapsed after registering (PART-03.5); neutral, no reasons. */
  conflict?: boolean
  deadlines: { registration_opens_at: string | null, registration_closes_at: string | null, cancellation_closes_at: string | null }
  limited: boolean
  free_places: number | null
  /** Optional: only when the server reports the capacity. */
  max_participants?: number | null
  /** PART-04: positions with free places, no names (D6). */
  positions?: PortalPosition[]
  slot_label?: string | null
  preferred_slot?: number | null
  preferred_label?: string | null
  eligibility: { ok: boolean, reasons: string[], audience_notice: string | null }
  may_register: boolean
  may_cancel: boolean
  register_blocked: PortalBlocked | null
  cancel_blocked: PortalBlocked | null
}

export interface PortalRegistrationPayload {
  target: PortalTarget
  reason_category?: PortalReason | ''
  reason_note?: string
  version?: number
  accept_waitlist?: boolean
  slot?: number | null
}

export interface PortalAbsencePayload {
  person: number
  from: string
  to: string
  reason_category?: PortalReason | ''
  reason_note?: string
}

export interface PortalAbsencePreviewRow {
  id: number
  title: string
  date: string
  start_time: string | null
  end_time: string | null
  place: string
  state: string
  action: 'cancel' | 'skip'
  skip: { code: string, detail: string } | null
}

export interface PortalAbsenceResult {
  person: number
  cancelled: { id: number, title: string, date: string, start_time: string | null }[]
  skipped: { id: number, title: string, date: string, start_time: string | null, code: string, detail: string }[]
}

export interface PortalNotice {
  id: number
  kind: string
  category?: string
  type?: string
  title: string
  count?: number
  link: string
  updated_at: string
  read: boolean
}

/**
 * Linked staff accounts use the same person, session and absence calls under
 * `/my/` (PORTAL-04.3); portal accounts keep `/portal/`.
 */
let personBase: '/portal' | '/my' = '/portal'

import type { ConsentStatus, PortalConsentOverview } from '@/types/privacy'
import type { PortalFeedbackEntry } from '@/types/events'
import type { PaginatedResponse } from '@/types/api'

export const portalApi = {
  /** Consents per child; every change is logged as a new row (DSGVO Art. 7). */
  consents() {
    return apiClient.get<PortalConsentOverview>('/portal/consents/')
  },
  changeConsent(data: { member: number, kind: string, status: ConsentStatus }) {
    return apiClient.post<PortalConsentOverview>('/portal/consents/', data)
  },
  /** Entries shown to parents for one person (issue #58). */
  feedback(member: number) {
    return apiClient.get<PaginatedResponse<PortalFeedbackEntry>>('/portal/feedback/', { params: { member, limit: 100 } })
  },
  useBase(base: '/portal' | '/my') {
    personBase = base
  },
  notifications() {
    return apiClient.get<{ results: PortalNotice[], unread: number }>('/portal/notifications/')
  },
  markNotificationRead(id: number) {
    return apiClient.post(`/portal/notifications/${id}/read/`)
  },
  sessions(person: number, params?: { from?: string, to?: string }) {
    return apiClient.get<{ person: number, sessions: PortalSessionItem[] }>(`${personBase}/sessions/`, { params: { person, ...params } })
  },
  setRegistration(sessionId: number, memberId: number, data: PortalRegistrationPayload) {
    return apiClient.put<PortalSessionItem>(`${personBase}/sessions/${sessionId}/registrations/${memberId}/`, data)
  },
  previewAbsence(data: PortalAbsencePayload) {
    return apiClient.post<{ person: number, sessions: PortalAbsencePreviewRow[], will_cancel: number, skipped: number }>(`${personBase}/absences/preview/`, data)
  },
  createAbsence(data: PortalAbsencePayload) {
    return apiClient.post<PortalAbsenceResult>(`${personBase}/absences/`, data)
  },
  invitationInfo(token: string) {
    // Header instead of query string: URLs end up in server logs.
    return apiClient.get<InvitationInfo>('/portal/invitations/accept/', { headers: { 'X-Invitation-Token': token } })
  },
  acceptInvitation(data: AcceptInvitationPayload) {
    return apiClient.post<{ username: string }>('/portal/invitations/accept/', data)
  },
  person(id: number) {
    return apiClient.get<PortalPersonData>(`${personBase}/people/${id}/`)
  },
  me() {
    return apiClient.get<PortalMe>(personBase === '/my' ? '/my/' : '/portal/me/')
  },
}
