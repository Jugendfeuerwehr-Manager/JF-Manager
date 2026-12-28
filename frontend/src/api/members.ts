import apiClient from './index'
import type {
  Member,
  MemberCreate,
  Parent,
  ParentCreate,
  Status,
  Group,
  Event,
  EventTypeCreate,
  EventType,
  PaginatedResponse
} from '@/types/api'
import type { EventCreate, EventListParams } from '@/types/events'
import type { LeavePayload } from '@/types/membership'
import type { GroupPolicyOverview, GroupPolicyTarget, GroupPolicyWrite } from '@/types/groupPolicies'
import type { MemberDeletionStrategy, MemberDeletionConflict } from '@/types/inventory'

// Re-export commonly used types so other modules can import them from this file
export type { Member, MemberCreate, Parent, ParentCreate, Status, Group, Event, EventType, PaginatedResponse }
export type { MemberDeletionStrategy, MemberDeletionConflict }

// Backwards-compatible alias for parameter type naming used in some stores
export type MemberParams = MemberListParams

export interface MemberListParams {
  limit?: number
  offset?: number
  search?: string
  /** Optional fields per member, comma-separated: street, zip_code, canSwimm, extra_fields, qualifications. */
  include?: string
  /** Exact birthday, YYYY-MM-DD (UX-02.2 duplicate check). */
  birthday?: string
  ordering?: string
  /** Column filters by parameter name, see utils/memberColumns.ts. */
  [filter: string]: string | number | undefined
}

export const membersApi = {
  list(params?: MemberListParams) {
    return apiClient.get<PaginatedResponse<Member>>('/members/', { params })
  },

  get(id: number) {
    return apiClient.get<Member>(`/members/${id}/`)
  },

  create(data: MemberCreate | FormData) {
    return apiClient.post<Member>('/members/', data, {
      headers: data instanceof FormData ? { 'Content-Type': 'multipart/form-data' } : {}
    })
  },

  update(id: number, data: Partial<MemberCreate> | FormData) {
    return apiClient.patch<Member>(`/members/${id}/`, data, {
      headers: data instanceof FormData ? { 'Content-Type': 'multipart/form-data' } : {}
    })
  },

  /** Adds and removes groups in one step; a move sends both (issue #76). Returns the groups afterwards. */
  changeGroups(id: number, change: { add?: number[], remove?: number[] }) {
    return apiClient.post<Group[]>(`/members/${id}/groups/`, change)
  },

  /** Health notes travel separately and need a fresh confirmation (Art. 9 DSGVO). */
  health(id: number) {
    return apiClient.get<{ health_notes: string }>(`/members/${id}/health/`)
  },
  saveHealth(id: number, healthNotes: string) {
    return apiClient.put<{ health_notes: string }>(`/members/${id}/health/`, { health_notes: healthNotes })
  },
  anonymize(id: number) {
    return apiClient.post<Member>(`/members/${id}/anonymize/`)
  },
  /** Record (or with ``left_at: null`` withdraw) a leave. */
  leave(id: number, data: LeavePayload) {
    return apiClient.post<Member>(`/members/${id}/leave/`, data)
  },
  delete(id: number) {
    return apiClient.delete(`/members/${id}/`)
  },

  deleteWithStrategy(id: number, strategy: MemberDeletionStrategy) {
    return apiClient.post(`/members/${id}/delete-with-strategy/`, { strategy })
  },

  getStatistics() {
    return apiClient.get<{
      total: number
      gender: { male: number; female: number; diverse: number; unknown: number }
      by_status: Array<{ name: string; color: string; count: number }>
      by_group: Array<{ name: string; count: number }>
      age: { avg: number; min: number; max: number; buckets: Array<{ label: string; count: number }> } | null
      can_swim: number
    }>('/members/statistics/')
  },

  getParents(id: number) {
    return apiClient.get<Parent[]>(`/members/${id}/parents/`)
  },

  getEvents(id: number) {
    return apiClient.get<Event[]>(`/members/${id}/events/`)
  },

  /** `filters`: filters and order of the list; without them the export holds every member. */
  exportExcel(columns?: string[], filters?: MemberListParams) {
    return apiClient.get('/members/export-excel/', {
      responseType: 'blob',
      headers: {
        'Accept': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
      },
      params: { ...filters, ...(columns?.length ? { columns: columns.join(',') } : {}) }
    })
  }
}

export const parentsApi = {
  list(params?: MemberListParams) {
    return apiClient.get<PaginatedResponse<Parent>>('/parents/', { params })
  },

  get(id: number) {
    return apiClient.get<Parent>(`/parents/${id}/`)
  },

  create(data: ParentCreate) {
    return apiClient.post<Parent>('/parents/', data)
  },

  update(id: number, data: Partial<ParentCreate>) {
    return apiClient.patch<Parent>(`/parents/${id}/`, data)
  },

  delete(id: number) {
    return apiClient.delete(`/parents/${id}/`)
  }
}

// Provide legacy method names some stores expect
// eslint-disable-next-line @typescript-eslint/no-explicit-any
;(parentsApi as any).getAll = function (params?: MemberListParams) {
  return parentsApi.list(params)
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
;(parentsApi as any).getById = function (id: number) {
  return parentsApi.get(id)
}

export const statusesApi = {
  list() {
    return apiClient.get<PaginatedResponse<Status>>('/statuses/')
  },

  get(id: number) {
    return apiClient.get<Status>(`/statuses/${id}/`)
  },

  create(data: Pick<Status, 'name' | 'color'> & Partial<Omit<Status, 'id' | 'name' | 'color'>>) {
    return apiClient.post<Status>('/statuses/', data)
  },

  update(id: number, data: Partial<Omit<Status, 'id'>>) {
    return apiClient.patch<Status>(`/statuses/${id}/`, data)
  },

  delete(id: number) {
    return apiClient.delete(`/statuses/${id}/`)
  }
}

export const groupsApi = {
  list() {
    return apiClient.get<PaginatedResponse<Group>>('/groups/')
  },

  get(id: number) {
    return apiClient.get<Group>(`/groups/${id}/`)
  },

  create(data: Omit<Group, 'id'>) {
    return apiClient.post<Group>('/groups/', data)
  },

  update(id: number, data: Partial<Omit<Group, 'id'>>) {
    return apiClient.patch<Group>(`/groups/${id}/`, data)
  },

  delete(id: number) {
    return apiClient.delete(`/groups/${id}/`)
  }
}

/** Whether members may be in several groups, per department (issue #76). */
export const groupPoliciesApi = {
  list() {
    return apiClient.get<GroupPolicyOverview>('/group-policies/')
  },

  update(target: GroupPolicyTarget, data: GroupPolicyWrite) {
    return apiClient.put<void>(`/group-policies/${target}/`, data)
  },
}

export const eventsApi = {
  list(params?: EventListParams & { search?: string; offset?: number }) {
    return apiClient.get<PaginatedResponse<Event>>('/events/', { params })
  },

  get(id: number) {
    return apiClient.get<Event>(`/events/${id}/`)
  },

  create(data: EventCreate) {
    return apiClient.post<Event>('/events/', data)
  },

  update(id: number, data: Partial<EventCreate>) {
    return apiClient.patch<Event>(`/events/${id}/`, data)
  },

  delete(id: number) {
    return apiClient.delete(`/events/${id}/`)
  },

  /** Text of an entry; for entries shown to parents the server asks for a fresh confirmation and logs it. */
  text(id: number) {
    return apiClient.get<{ notes: string }>(`/events/${id}/text/`)
  }
}

export const eventTypesApi = {
  list() {
    return apiClient.get<PaginatedResponse<EventType>>('/event-types/')
  },

  get(id: number) {
    return apiClient.get<EventType>(`/event-types/${id}/`)
  },

  create(data: EventTypeCreate) {
    return apiClient.post<EventType>('/event-types/', data)
  },

  update(id: number, data: Partial<EventTypeCreate>) {
    return apiClient.patch<EventType>(`/event-types/${id}/`, data)
  },

  delete(id: number) {
    return apiClient.delete(`/event-types/${id}/`)
  }
}
