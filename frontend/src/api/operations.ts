import apiClient from './index'
import type {
  Briefing, CrewCandidates, DiaryEntry, Operation, OperationLine, OperationListRow, OperationStatistics, ReportAnswers, ReportTemplate,
  ReportTemplateOptions, ReportTextBlock, TotalReport, VehicleReport, VehicleReportPatch, AssetRef,
  ConfirmationOptions, ConfirmationRequest, SeatPlan, SeatPlanInput, SeatPlanOptions, SeatPlanVehicle,
} from '@/types/operations'

export type { Briefing, Operation, OperationListRow } from '@/types/operations'

const line = (id: number, vehicleLine: number) => `/operations/${id}/vehicles/${vehicleLine}`

export const operationsApi = {
  list: (year?: number) => apiClient.get<OperationListRow[]>('/operations/', { params: year ? { year } : {} }),
  get: (id: number) => apiClient.get<Operation>(`/operations/${id}/`),
  create: (data: Partial<Operation>) => apiClient.post<Operation>('/operations/', data),
  update: (id: number, data: Partial<Operation> & { reason?: string }) => apiClient.patch<Operation>(`/operations/${id}/`, data),
  remove: (id: number) => apiClient.delete(`/operations/${id}/`),
  addLine: (id: number, kind: OperationLine, data: Record<string, unknown>) => apiClient.post<Operation>(`/operations/${id}/${kind}/`, data),
  updateLine: (id: number, kind: OperationLine, lineId: number, data: Record<string, unknown>) =>
    apiClient.patch<Operation>(`/operations/${id}/${kind}/${lineId}/`, data),
  removeLine: (id: number, kind: OperationLine, lineId: number, reason = '') =>
    apiClient.delete<Operation>(`/operations/${id}/${kind}/${lineId}/`, { data: reason ? { reason } : {} }),
  diary: (id: number, data: Partial<DiaryEntry> & { reason?: string }) => apiClient.post<Operation>(`/operations/${id}/diary/`, data),
  crewCandidates: (id: number, all = false, vehicle?: number) =>
    apiClient.get<CrewCandidates>(`/operations/${id}/crew-candidates/`, { params: { ...(all ? { all: 1 } : {}), ...(vehicle ? { vehicle } : {}) } }),
  vehicleOptions: (id: number) => apiClient.get<AssetRef[]>(`/operations/${id}/vehicle-options/`),
  confirm: (id: number, people: number[]) => apiClient.post<Operation>(`/operations/${id}/confirm/`, { people }),
  finalize: (id: number) => apiClient.post<Operation>(`/operations/${id}/finalize/`, {}),
  statistics: (year: number, department?: number | null) =>
    apiClient.get<OperationStatistics>('/operations/statistics/', { params: { year, ...(department ? { department } : {}) } }),
  costExport: (id: number) => apiClient.get<Blob>(`/operations/${id}/cost-export/`, { responseType: 'blob' }),

  vehicleReport: (id: number, vehicleLine: number) => apiClient.get<VehicleReport>(`${line(id, vehicleLine)}/report/`),
  saveVehicleReport: (id: number, vehicleLine: number, data: VehicleReportPatch) =>
    apiClient.put<VehicleReport>(`${line(id, vehicleLine)}/report/`, data),
  submitVehicleReport: (id: number, vehicleLine: number, reason = '') =>
    apiClient.post<Pick<VehicleReport, 'status' | 'revision' | 'submitted_at'>>(`${line(id, vehicleLine)}/report/submit/`, reason ? { reason } : {}),
  remind: (id: number, vehicleLine: number) => apiClient.post<{ reminded: number }>(`${line(id, vehicleLine)}/remind/`, {}),
  totalReport: (id: number) => apiClient.get<TotalReport>(`/operations/${id}/report/`),
  saveTotalReport: (id: number, data: { revision?: number; kind?: string; answers?: ReportAnswers; text?: string; reason?: string }) =>
    apiClient.put<TotalReport>(`/operations/${id}/report/`, data),

  templates: () => apiClient.get<ReportTemplate[]>('/operations/report-templates/'),
  template: (id: number) => apiClient.get<ReportTemplate>(`/operations/report-templates/${id}/`),
  createTemplate: (data: Partial<ReportTemplate>) => apiClient.post<ReportTemplate>('/operations/report-templates/', data),
  updateTemplate: (id: number, data: Partial<ReportTemplate>) => apiClient.patch<ReportTemplate>(`/operations/report-templates/${id}/`, data),
  removeTemplate: (id: number) => apiClient.delete(`/operations/report-templates/${id}/`),
  publishTemplate: (id: number) => apiClient.post<ReportTemplate>(`/operations/report-templates/${id}/publish/`, {}),
  templateOptions: () => apiClient.get<ReportTemplateOptions>('/operations/report-templates/options/'),
  installTemplates: (department: number | null) => apiClient.post<{ created: number }>('/operations/report-templates/install-defaults/', { department }),
  textBlocks: () => apiClient.get<ReportTextBlock[]>('/operations/text-blocks/'),
  saveTextBlock: (data: Partial<ReportTextBlock>) =>
    data.id
      ? apiClient.patch<ReportTextBlock>(`/operations/text-blocks/${data.id}/`, data)
      : apiClient.post<ReportTextBlock>('/operations/text-blocks/', data),
  removeTextBlock: (id: number) => apiClient.delete(`/operations/text-blocks/${id}/`),

  seatPlans: () => apiClient.get<SeatPlan[]>('/operations/seat-plans/'),
  seatPlanOptions: () => apiClient.get<SeatPlanOptions>('/operations/seat-plans/options/'),
  saveSeatPlan: ({ id, ...data }: SeatPlanInput) =>
    id ? apiClient.patch<SeatPlan>(`/operations/seat-plans/${id}/`, data) : apiClient.post<SeatPlan>('/operations/seat-plans/', data),
  removeSeatPlan: (id: number) => apiClient.delete(`/operations/seat-plans/${id}/`),
  assignSeatPlan: (vehicle: number, plan: number | null) =>
    apiClient.post<SeatPlanVehicle>('/operations/seat-plans/assign/', { vehicle, plan }),

  confirmations: (id: number) => apiClient.get<ConfirmationOptions>(`/operations/${id}/confirmations/`),
  sendConfirmations: (id: number, data: ConfirmationRequest) => apiClient.post<ConfirmationOptions>(`/operations/${id}/confirmations/`, data),
  confirmationFile: (id: number, data: ConfirmationRequest) =>
    apiClient.post<Blob>(`/operations/${id}/confirmations/download/`, data, { responseType: 'blob' }),

  briefings: () => apiClient.get<Briefing[]>('/operations/briefings/'),
  saveBriefing: (data: Briefing) =>
    data.id ? apiClient.patch<Briefing>(`/operations/briefings/${data.id}/`, data) : apiClient.post<Briefing>('/operations/briefings/', data),
  removeBriefing: (id: number) => apiClient.delete(`/operations/briefings/${id}/`),
  dueBriefings: () => apiClient.get<{ id: number; title: string; repeat_on: string; overdue: boolean }[]>('/operations/briefings/due/'),
  answerBriefing: (id: number, answer: 'yes' | 'no', text = '') => apiClient.post(`/operations/briefings/${id}/answer/`, { answer, text }),
}

/** Uhrzeit/Datum kurz (de-DE). */
export function formatTime(value: string | null | undefined) {
  if (!value) return ''
  return new Date(value).toLocaleString('de-DE', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' })
}

/** Für <input type="datetime-local">: lokale Zeit ohne Sekunden. */
export function toLocalInput(value: string | null | undefined) {
  if (!value) return ''
  const d = new Date(value)
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
}

export function fromLocalInput(value: string) {
  return value ? new Date(value).toISOString() : null
}
