import apiClient from './index'
import type { PaginatedResponse } from '@/types/common'
import type { MemberViewData, SavedMemberView } from '@/types/memberTable'

/** Own named views of the member table (issue #70); never search texts. */
export const memberViewsApi = {
  list: (department: number | null) =>
    apiClient.get<PaginatedResponse<SavedMemberView>>('/saved-list-views/', { params: { view: 'members', department: department ?? undefined } }),
  create: (department: number | null, name: string, data: MemberViewData) =>
    apiClient.post<SavedMemberView>('/saved-list-views/', { view: 'members', department, name, data }),
  update: (id: number, changes: { name?: string; data?: MemberViewData }) =>
    apiClient.patch<SavedMemberView>(`/saved-list-views/${id}/`, changes),
  remove: (id: number) => apiClient.delete(`/saved-list-views/${id}/`),
}
