import apiClient from './index'
import type { MemberCardFieldsOverview, MemberCardFieldsTarget } from '@/types/memberTable'

/** Fields on the phone cards per organisation and department (issue #70). */
export const memberCardFieldsApi = {
  list: () => apiClient.get<MemberCardFieldsOverview>('/member-card-fields/'),
  update: (target: MemberCardFieldsTarget, data: { fields: string[] | null; version: number }) =>
    apiClient.put<void>(`/member-card-fields/${target}/`, data),
}
