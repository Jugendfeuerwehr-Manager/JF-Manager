import apiClient from './index'
import type { PaginatedResponse } from '@/types/qualifications'
import type { Accident, AccidentChange, AccidentInput, AccidentOptions, AccidentRow, AccidentSource } from '@/types/accidents'

export const accidentsApi = {
  list: (params: { open?: 1; limit?: number; offset?: number } = {}) => apiClient.get<PaginatedResponse<AccidentRow>>('/accidents/', { params }),
  get: (id: number) => apiClient.get<Accident>(`/accidents/${id}/`),
  options: (source: AccidentSource) => apiClient.get<AccidentOptions>('/accidents/options/', { params: source }),
  create: (data: AccidentInput) => apiClient.post<{ id: number; may_view: boolean }>('/accidents/', data),
  update: (id: number, data: AccidentChange) => apiClient.patch<Accident>(`/accidents/${id}/`, data),
}
