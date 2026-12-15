import apiClient from './index'
import type {
  IndividualPermissions,
  RoleAssignmentInput,
  RoleAssignmentOptions,
  RoleAssignmentPreview,
  RoleExplanation,
} from '@/types/role-assignments'

export const roleAssignmentsApi = {
  options: () => apiClient.get<RoleAssignmentOptions>('/role-assignments/options/'),
  explain: (user?: number) => apiClient.get<{ roles: RoleExplanation[] }>('/role-assignments/explain/', { params: { user } }),
  preview: (data: RoleAssignmentInput) => apiClient.post<RoleAssignmentPreview>('/role-assignments/preview/', data),
  apply: (data: RoleAssignmentInput & { fingerprint: string }) => apiClient.post<{ saved: boolean; roles: RoleExplanation[] }>('/role-assignments/apply/', data),
  individual: (user: number) => apiClient.get<IndividualPermissions>('/role-assignments/individual/', { params: { user } }),
  setIndividual: (data: { user_id: number; department_id: number | null; permissions: string[] }) =>
    apiClient.post<IndividualPermissions>('/role-assignments/individual/', data),
}
