import apiClient from './index'
import type {
  CalendarOverview, CreatedCalendarSubscription, DutyAnswerInput, DutyDetail, DutyList, StaffResponses,
} from '@/types/duties'
import type { ResponseRequestResult } from './participation'

export const dutiesApi = {
  list() {
    return apiClient.get<DutyList>('/my/duties/')
  },
  detail(id: number) {
    return apiClient.get<DutyDetail>(`/my/duties/${id}/`)
  },
  respond(id: number, body: DutyAnswerInput) {
    return apiClient.put<DutyDetail>(`/my/duties/${id}/response/`, body)
  },
}

export const staffResponsesApi = {
  list(sessionId: number) {
    return apiClient.get<StaffResponses>(`/participation/sessions/${sessionId}/staff-responses/`)
  },
  record(sessionId: number, userId: number, body: DutyAnswerInput) {
    return apiClient.put<StaffResponses>(`/participation/sessions/${sessionId}/staff-responses/${userId}/`, body)
  },
  ask(sessionId: number) {
    return apiClient.post<ResponseRequestResult>(`/participation/sessions/${sessionId}/request-response/`, { audience: 'staff' })
  },
}

export const calendarApi = {
  overview() {
    return apiClient.get<CalendarOverview>('/my/calendar/')
  },
  create(name: string) {
    return apiClient.post<CreatedCalendarSubscription>('/my/calendar/', { name })
  },
  revoke(id: number) {
    return apiClient.delete<void>(`/my/calendar/${id}/`)
  },
}
