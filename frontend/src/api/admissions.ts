/**
 * Admissions API – application forms and text blocks. Only HTTP, no logic.
 */
import apiClient from './index'
import type { PaginatedResponse } from '@/types/common'
import type {
  AdmissionForm,
  AdmissionFormCreate,
  AdmissionFormPage,
  AdmissionFormUpdate,
  AdmissionFormVersion,
  AdmissionTextBlock,
  AdmissionTextBlockPage,
  AdmissionVoucher,
  ApplicationDeletionImpact,
  ApplicationDetail,
  ApplicationExport,
  ApplicationListItem,
  ApplicationStatus,
  ApplicationVerification,
  BuilderReferences,
  CommitteeMeeting,
  CommitteeMeetingInput,
  CreatedVoucher,
  DecisionInput,
  MeetingDeletionImpact,
  ParentSuggestion,
  PublicAdmissionForm,
  PublicSealCheck,
  PublicSubmitResult,
  TakeOverInput,
  TextBlockDeletionImpact,
  VoucherCreate
} from '@/types/admissions'

export const admissionFormsApi = {
  list: (params?: { department?: number; is_active?: boolean; limit?: number }) =>
    apiClient.get<AdmissionFormPage>('/admissions/forms/', { params }),
  get: (id: number) => apiClient.get<AdmissionForm>(`/admissions/forms/${id}/`),
  create: (data: AdmissionFormCreate) => apiClient.post<AdmissionForm>('/admissions/forms/', data),
  update: (id: number, data: AdmissionFormUpdate) => apiClient.patch<AdmissionForm>(`/admissions/forms/${id}/`, data),
  remove: (id: number) => apiClient.delete(`/admissions/forms/${id}/`),
  publish: (id: number, changeNote = '') =>
    apiClient.post<AdmissionFormVersion>(`/admissions/forms/${id}/publish/`, { change_note: changeNote }),
  versions: (id: number) => apiClient.get<AdmissionFormVersion[]>(`/admissions/forms/${id}/versions/`),
  references: (form?: number) =>
    apiClient.get<BuilderReferences>('/admissions/forms/references/', { params: form ? { form } : undefined })
}

export const admissionTextBlocksApi = {
  list: () => apiClient.get<AdmissionTextBlockPage>('/admissions/text-blocks/', { params: { limit: 200 } }),
  create: (data: Pick<AdmissionTextBlock, 'title' | 'body' | 'department'>) =>
    apiClient.post<AdmissionTextBlock>('/admissions/text-blocks/', data),
  update: (id: number, data: Partial<Pick<AdmissionTextBlock, 'title' | 'body'>>) =>
    apiClient.patch<AdmissionTextBlock>(`/admissions/text-blocks/${id}/`, data),
  remove: (id: number) => apiClient.delete(`/admissions/text-blocks/${id}/`),
  deletionImpact: (id: number) =>
    apiClient.get<TextBlockDeletionImpact>(`/admissions/text-blocks/${id}/deletion-impact/`)
}

export const admissionVouchersApi = {
  list: (params?: { form?: number; limit?: number }) =>
    apiClient.get<PaginatedResponse<AdmissionVoucher>>('/admissions/vouchers/', { params }),
  create: (data: VoucherCreate) => apiClient.post<CreatedVoucher>('/admissions/vouchers/', data),
  revoke: (id: number) => apiClient.post<AdmissionVoucher>(`/admissions/vouchers/${id}/revoke/`)
}

export const applicationsApi = {
  list: (params?: { status?: ApplicationStatus; department?: number; limit?: number; search?: string }) =>
    apiClient.get<PaginatedResponse<ApplicationListItem>>('/admissions/applications/', { params }),
  get: (id: number) => apiClient.get<ApplicationDetail>(`/admissions/applications/${id}/`),
  verify: (id: number) => apiClient.get<ApplicationVerification>(`/admissions/applications/${id}/verify/`),
  parentSuggestions: (id: number) =>
    apiClient.get<ParentSuggestion[][]>(`/admissions/applications/${id}/parent-suggestions/`),
  decide: (id: number, data: DecisionInput) =>
    apiClient.post<ApplicationDetail>(`/admissions/applications/${id}/decide/`, data),
  takeOver: (id: number, data: TakeOverInput) =>
    apiClient.post<{ member: number }>(`/admissions/applications/${id}/take-over/`, data),
  exportSealed: (id: number) => apiClient.get<ApplicationExport>(`/admissions/applications/${id}/export/`),
  remove: (id: number) => apiClient.delete(`/admissions/applications/${id}/`),
  deletionImpact: (id: number) =>
    apiClient.get<ApplicationDeletionImpact>(`/admissions/applications/${id}/deletion-impact/`)
}

export const meetingsApi = {
  list: (params?: { department?: number; limit?: number }) =>
    apiClient.get<PaginatedResponse<CommitteeMeeting>>('/admissions/meetings/', { params }),
  create: (data: CommitteeMeetingInput) => apiClient.post<CommitteeMeeting>('/admissions/meetings/', data),
  update: (id: number, data: Partial<CommitteeMeetingInput>) =>
    apiClient.patch<CommitteeMeeting>(`/admissions/meetings/${id}/`, data),
  remove: (id: number) => apiClient.delete(`/admissions/meetings/${id}/`),
  deletionImpact: (id: number) => apiClient.get<MeetingDeletionImpact>(`/admissions/meetings/${id}/deletion-impact/`),
  decide: (id: number, data: DecisionInput & { applications: number[] }) =>
    apiClient.post<{ decided: number[] }>(`/admissions/meetings/${id}/decide/`, data)
}

/** JSON, or multipart with the JSON as ``payload`` and each PDF as ``file:<key>``. */
export type PublicSubmitBody = Record<string, unknown> | FormData

const multipart = (body: PublicSubmitBody) =>
  body instanceof FormData ? { 'Content-Type': 'multipart/form-data' } : {}

/** Public endpoints: the voucher code goes in a header, never in the URL. */
export const publicAdmissionApi = {
  form: (code: string) =>
    apiClient.get<PublicAdmissionForm>('/public/admissions/', { headers: { 'X-Admission-Code': code } }),
  submit: (code: string, body: PublicSubmitBody) =>
    apiClient.post<PublicSubmitResult>('/public/admissions/', body, {
      headers: { 'X-Admission-Code': code, ...multipart(body) }
    }),
  publicForm: (slug: string) => apiClient.get<PublicAdmissionForm>(`/public/admissions/form/${encodeURIComponent(slug)}/`),
  submitPublic: (slug: string, body: PublicSubmitBody) =>
    apiClient.post<PublicSubmitResult>(`/public/admissions/form/${encodeURIComponent(slug)}/`, body, {
      headers: multipart(body)
    }),
  verify: (publicId: string) => apiClient.get<PublicSealCheck>(`/public/admissions/verify/${encodeURIComponent(publicId)}/`)
}
