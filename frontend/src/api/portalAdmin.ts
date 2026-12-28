import apiClient from './index'

export type AccessKind = 'parent' | 'member'
export type AccessState = 'none' | 'invited' | 'expired' | 'active' | 'suspended'
export type InvitationState = 'open' | 'expired' | 'accepted' | 'revoked'

export interface Paginated<T> { count: number, next: string | null, previous: string | null, results: T[] }

export interface AccessRecord {
  kind: AccessKind
  id: number
  name: string
  email: string
  state: AccessState
  children: string[]
}

export interface PortalInvitation {
  id: number
  kind: AccessKind
  parent: number | null
  member: number | null
  person_name: string
  email: string
  state: InvitationState
  created_at: string
  created_by_name: string
  sent_at: string | null
  expires_at: string
  accepted_at: string | null
  revoked_at: string | null
}

export interface ChildAccess {
  member: number
  name: string
  access_ends_on: string | null
  extended_until: string | null
  ended: boolean
  ends_soon: boolean
  /** No birthday right: extending is not possible. */
  birthday_hidden?: boolean
  /** The end is the 18th birthday and therefore left out. */
  end_hidden?: boolean
}

export interface AccessDetail {
  kind: AccessKind
  id: number
  name: string
  email: string
  state: AccessState
  account: null | { username: string, is_active: boolean, last_login: string | null, linked_at: string }
  invitations: PortalInvitation[]
  children: ChildAccess[]
}

export interface EndingEntry {
  parent: number
  parent_name: string
  member: number
  name: string
  access_ends_on: string | null
  extended_until: string | null
  ended: boolean
  ends_soon: boolean
  /** No birthday right: extending is not possible. */
  birthday_hidden?: boolean
  /** The end is the 18th birthday and therefore left out. */
  end_hidden?: boolean
}

export interface BulkResult { parent: number, result: 'sent' | 'skipped', code?: string, detail?: string }

export interface RecordsQuery { kind: AccessKind, state?: AccessState | '', search?: string, limit?: number, offset?: number }
export interface Subject { parent?: number, member?: number }

export type Audience = 'parents' | 'members'
export type Visibility = 'visible' | 'hidden'
export type Ceiling = 'allowed' | 'locked'
export type MemberPortalMode = 'off' | 'min_age' | 'all'
export type PerAudience<T> = Partial<Record<Audience, T>>

export interface PolicyCategory { key: string, label: string, hint: string, fixed: boolean, audiences: Audience[] }
export interface OrganizationPolicy {
  editable: boolean
  version: number
  member_portal_mode: MemberPortalMode
  member_portal_min_age: number | null
  effective: Record<string, PerAudience<Visibility>>
  ceiling: Record<string, PerAudience<Ceiling>>
}
export interface DepartmentPolicy {
  id: number
  name: string
  editable: boolean
  version: number
  member_portal_mode: '' | MemberPortalMode
  member_portal_min_age: number | null
  overrides: Record<string, PerAudience<Visibility>>
  effective: Record<string, PerAudience<Visibility>>
  locked: Record<string, PerAudience<boolean>>
  member_portal: { mode: MemberPortalMode, min_age: number | null, eligible: number, missing_birthday: number }
}
export interface PolicyOverview {
  categories: PolicyCategory[]
  never_visible: string
  organization: OrganizationPolicy
  departments: DepartmentPolicy[]
}
export interface PolicyUpdate {
  version: number
  visibility?: Record<string, PerAudience<Visibility | ''>>
  ceiling?: Record<string, PerAudience<Ceiling | ''>>
  member_portal_mode?: '' | MemberPortalMode
  member_portal_min_age?: number | null
}

export const portalAdminApi = {
  policies() { return apiClient.get<PolicyOverview>('/portal/policies/') },
  savePolicy(scope: 'org' | number, data: PolicyUpdate) {
    return apiClient.put<PolicyOverview>(`/portal/policies/${scope}/`, data)
  },
  records(params: RecordsQuery) {
    return apiClient.get<Paginated<AccessRecord>>('/portal/access/records/', { params })
  },
  detail(subject: Subject) {
    return apiClient.get<AccessDetail>('/portal/access/', { params: subject })
  },
  invite(id: number, kind: AccessKind = 'parent') {
    return apiClient.post<PortalInvitation>('/portal/invitations/', kind === 'parent' ? { parent: id } : { member: id })
  },
  resend(id: number) {
    return apiClient.post<PortalInvitation>(`/portal/invitations/${id}/resend/`)
  },
  revoke(id: number) {
    return apiClient.post<PortalInvitation>(`/portal/invitations/${id}/revoke/`)
  },
  invitations(params: { parent?: number, limit?: number, offset?: number } = {}) {
    return apiClient.get<Paginated<PortalInvitation>>('/portal/invitations/', { params })
  },
  bulkInvite(parents: number[]) {
    return apiClient.post<{ results: BulkResult[] }>('/portal/invitations/bulk/', { parents })
  },
  suspend(subject: Subject) { return apiClient.post<AccessDetail>('/portal/access/suspend/', subject) },
  resume(subject: Subject) { return apiClient.post<AccessDetail>('/portal/access/resume/', subject) },
  end(subject: Subject) { return apiClient.post<AccessDetail>('/portal/access/end/', subject) },
  extend(data: { parent: number, member: number, until: string, reason: string }) {
    return apiClient.post<AccessDetail>('/portal/access/extensions/', data)
  },
  ending() {
    return apiClient.get<EndingEntry[]>('/portal/access/ending/')
  },
}
