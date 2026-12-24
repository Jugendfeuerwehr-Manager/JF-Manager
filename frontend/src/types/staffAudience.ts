/** Defaults and staff circles per department (issue #57). */
import type { ParticipationMode, WaitlistMode } from '@/api/participation'

export interface ParticipationDefaultValues {
  mode: ParticipationMode
  registration_offset_h: number
  cancellation_offset_h: number
  waitlist_mode: WaitlistMode
  urgent_notice_h: number
  staff_request: boolean
  staff_response_offset_h: number
  decline_reason_required: boolean
  reminders_open: number[]
  reminders_start: number[]
  quiet_from: string
  quiet_until: string
}

export type DefaultsTarget = 'org' | number

export interface DefaultsRow {
  /** false: the values of the organisation (or the built-in ones) apply. */
  own: boolean
  effective: ParticipationDefaultValues
  editable: boolean
  version: number
}

export interface DefaultsOverview {
  organization: DefaultsRow
  departments: Array<DefaultsRow & { id: number, name: string }>
}

export interface StaffCircle {
  id: number
  department: number
  name: string
  users: number[]
  roles: number[]
  is_default: boolean
  archived: boolean
  version: number
  /** Everybody reached right now: chosen accounts and holders of the roles. */
  member_ids: number[]
}

export interface StaffCircleInput {
  name: string
  users: number[]
  roles: number[]
  is_default: boolean
}

export interface AudienceChoices {
  circles: StaffCircle[]
  default_member_ids: number[]
  default_right: string
  people: Array<{ id: number, name: string }>
  roles: Array<{ id: number, name: string }>
}

/** Who is asked for a service; empty lists mean the default circle of the department. */
export interface AudienceSelection { circles: number[], users: number[] }

export interface NewServiceAudience extends AudienceSelection { restricted: boolean }

/** Fields of the create calls; only sent when something was chosen. */
export interface NewServiceAudienceInput { restricted?: boolean, staff_circles?: number[], staff_users?: number[] }

export const emptyAudience = (): NewServiceAudience => ({ circles: [], users: [], restricted: false })

export function audienceInput(audience: NewServiceAudience): NewServiceAudienceInput {
  return {
    ...(audience.restricted ? { restricted: true } : {}),
    ...(audience.circles.length ? { staff_circles: audience.circles } : {}),
    ...(audience.users.length ? { staff_users: audience.users } : {}),
  }
}
