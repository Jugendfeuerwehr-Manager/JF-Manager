import apiClient from './index'
import type { PaginatedResponse } from '@/types/qualifications'
import type {
  BulkCandidates, BulkInput, EvidenceMatrix, EvidenceSubmission, FunctionInput, OwnEvidence, ReadinessOverview,
} from '@/types/readiness'

const ownUrl = (portal: boolean) => (portal ? '/portal/evidence/' : '/my/evidence/')

export const readinessApi = {
  overview: () => apiClient.get<ReadinessOverview>('/readiness/'),
  createFunction: (data: FunctionInput) => apiClient.post('/readiness/', data),
  updateFunction: (id: number, data: Partial<FunctionInput>) => apiClient.patch(`/readiness/${id}/`, data),
  removeFunction: (id: number) => apiClient.delete(`/readiness/${id}/`),
  matrix: () => apiClient.get<EvidenceMatrix>('/qualifications/matrix/'),

  candidates: (type?: number) => apiClient.get<BulkCandidates>('/qualifications/bulk/', { params: type ? { type } : {} }),
  record: (data: BulkInput) => apiClient.post<{ created: number }>('/qualifications/bulk/', data),

  submissions: () => apiClient.get<PaginatedResponse<EvidenceSubmission>>('/qualifications/submissions/', { params: { limit: 100 } }),
  submissionFile: (id: number) => apiClient.get<Blob>(`/qualifications/submissions/${id}/file/`, { responseType: 'blob' }),
  decide: (id: number, data: { accept: boolean; date_acquired?: string; reason?: string }) =>
    apiClient.post(`/qualifications/submissions/${id}/decide/`, data),

  own: (portal = false) => apiClient.get<OwnEvidence>(ownUrl(portal)),
  handIn: (data: FormData, portal = false) => apiClient.post<OwnEvidence>(ownUrl(portal), data, { headers: { 'Content-Type': 'multipart/form-data' } }),
}
