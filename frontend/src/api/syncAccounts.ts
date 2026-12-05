import apiClient from './index'

/** Rights proposal for one JF Manager department, derived from the MP-FEUER rights of one account. */
export interface AccountDepartmentProposal {
  department_id: number
  department: string
  kind: 'PER' | 'JUG' | 'KIN'
  permissions: string[]
  /** Health, bank or role rights: only applied when the approver ticks them. */
  sensitive: string[]
  /** Equipment group code → level (1 view, 2 inspect, 3 manage). */
  equipment: Record<string, number>
  /** Offered but not yet active (needs approval). */
  added: string[]
  equipment_added: Record<string, number>
  active: string[]
}

export interface AccountProposal {
  departments: AccountDepartmentProposal[]
  organization: { permissions: string[]; sensitive: string[] }
  organization_active: string[]
  removed: { department_id: number; permissions: string[] }[]
  unmapped: string[]
  later: string[]
  pending: boolean
}

export interface ExternalAccount {
  id: number
  external_id: string
  username: string
  number: string
  short_sign: string
  first_name: string
  last_name: string
  email: string
  is_admin: boolean
  is_active_source: boolean
  uses_directory: boolean
  profiles: string[]
  user: { id: number; username: string; name: string; email: string; is_active: boolean } | null
  member: { id: number; name: string } | null
  user_created: boolean
  approved_at: string | null
  approved_by: string | null
  proposal: AccountProposal
  suggestions: { users: { id: number; username: string; name: string }[]; members: { id: number; name: string }[] }
  last_seen_at: string
}

export interface ApprovePayload {
  include_sensitive?: string[]
  link_user?: number | null
  create_user?: boolean
  username?: string
  email?: string
  member?: number | null
}

export const syncAccountsApi = {
  list: () => apiClient.get<ExternalAccount[]>('/sync-accounts/'),
  approve: (id: number, payload: ApprovePayload) => apiClient.post<ExternalAccount>(`/sync-accounts/${id}/approve/`, payload),
  invite: (id: number) => apiClient.post<ExternalAccount>(`/sync-accounts/${id}/invite/`),
  revoke: (id: number) => apiClient.post<ExternalAccount>(`/sync-accounts/${id}/revoke/`),
}
