import apiClient from './index'
import type {
  AudienceChoices, DefaultsOverview, DefaultsTarget, ParticipationDefaultValues, StaffCircle, StaffCircleInput,
} from '@/types/staffAudience'

export const staffAudienceApi = {
  defaults() {
    return apiClient.get<DefaultsOverview>('/participation/defaults/')
  },
  /** `values: null` removes the own values of a department ("wie Organisation"). */
  saveDefaults(target: DefaultsTarget, values: ParticipationDefaultValues | null, version: number) {
    return apiClient.put<DefaultsOverview>(`/participation/defaults/${target}/`, { values, version })
  },
  choices(department: number) {
    return apiClient.get<AudienceChoices>('/participation/circles/', { params: { department } })
  },
  createCircle(department: number, body: StaffCircleInput) {
    return apiClient.post<StaffCircle>('/participation/circles/', { department, ...body })
  },
  updateCircle(id: number, body: StaffCircleInput & { archived: boolean, version: number }) {
    return apiClient.put<StaffCircle>(`/participation/circles/${id}/`, body)
  },
}
