/**
 * Document templates API – only HTTP, no logic.
 */
import apiClient from './index'
import type { PaginatedResponse } from '@/types/common'
import type {
  DocumentEntries,
  DocumentPlaceholders,
  DocumentSampleKind,
  DocumentTemplate,
  DocumentTemplateInput,
} from '@/types/documents'

const BASE = '/document-templates/'
const MULTIPART = { headers: { 'Content-Type': 'multipart/form-data' } }

function toFormData(data: DocumentTemplateInput): FormData {
  const form = new FormData()
  form.append('name', data.name)
  form.append('description', data.description)
  // An empty value is the organisation (department = null).
  form.append('department', data.department === null ? '' : String(data.department))
  form.append('is_active', String(data.is_active))
  if (data.file) form.append('file', data.file)
  return form
}

export const documentsApi = {
  list: () => apiClient.get<PaginatedResponse<DocumentTemplate>>(BASE, { params: { limit: 500 } }),
  create: (data: DocumentTemplateInput) => apiClient.post<DocumentTemplate>(BASE, toFormData(data), MULTIPART),
  update: (id: number, data: DocumentTemplateInput) =>
    apiClient.patch<DocumentTemplate>(`${BASE}${id}/`, toFormData(data), MULTIPART),
  remove: (id: number) => apiClient.delete(`${BASE}${id}/`),
  placeholders: () => apiClient.get<DocumentPlaceholders>(`${BASE}placeholders/`),
  download: (id: number) => apiClient.get<Blob>(`${BASE}${id}/download/`, { responseType: 'blob' }),
  sample: (kind: DocumentSampleKind) =>
    apiClient.get<Blob>(`${BASE}sample/`, { params: { kind }, responseType: 'blob' }),
  generate: (id: number, memberIds: number[], entries?: DocumentEntries) =>
    apiClient.post<Blob>(`${BASE}${id}/generate/`, { member_ids: memberIds, ...entries }, { responseType: 'blob' }),
}
