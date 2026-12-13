import apiClient from './index'

export interface AssetRef { id: number; name: string; number: string; plate: string }
export interface OperationPerson {
  id: number
  member: number
  member_name: string
  vehicle: number | null
  vehicle_ref: AssetRef | null
  task: string
  started_at: string | null
  ended_at: string | null
  self_checked_in: boolean
  respiratory: boolean
  breathing_apparatus: number | null
  apparatus_ref: AssetRef | null
  mask: number | null
  mask_ref: AssetRef | null
  respiratory_minutes: number | null
  pressure_start: number | null
  pressure_end: number | null
  confirmed_at: string | null
  notes: string
}
export interface OperationVehicle {
  id: number
  vehicle: number
  vehicle_ref: AssetRef
  departed_at: string | null
  arrived_at: string | null
  left_at: string | null
  returned_at: string | null
  kilometres: string | null
  notes: string
}
export interface OperationEquipment { id: number; asset: number; asset_ref: AssetRef; quantity: string; check_requested: boolean; notes: string }
export interface DiaryEntry { id: number; at: string; sender: string; recipient: string; message: string }
export interface OperationListRow {
  id: number
  department: number
  number: string
  keyword: string
  kind: string
  alarm_at: string
  city: string
  street: string
  status: 'open' | 'finalized'
  people_count: number
}
export interface Operation extends OperationListRow {
  category: string
  alarmed_by: string
  leader: string
  emergency_call_at: string | null
  ended_at: string | null
  place_object: string
  postal_code: string
  district: string
  place_note: string
  situation: string
  cause: string
  course: string
  weather: string
  report: string
  rescued_people: number | null
  injured_people: number | null
  dead_people: number | null
  rescued_animals: number | null
  notes: string
  finalized_at: string | null
  self_check_in: boolean
  vehicles: OperationVehicle[]
  people: OperationPerson[]
  equipment: OperationEquipment[]
  diary: DiaryEntry[]
  changes: { at: string; reason: string; fields: string[] }[]
  may: { change: boolean; finalize: boolean }
  checks_requested?: number
}
export interface OpenOperation { id: number; keyword: string; alarm_at: string; place: string; checked_in: boolean }
export interface Briefing {
  id?: number
  department: number | null
  number: string
  title: string
  kind: string
  topic: string
  starts_at: string
  ends_at: string | null
  repeat_on: string | null
  leader: string
  place: string
  report: string
  participants?: { id: number; member: number; member_name: string; attended: boolean; answer: '' | 'yes' | 'no'; answer_text: string; answered_at: string | null }[]
  materials?: AssetRef[]
  member_ids?: number[]
  asset_ids?: number[]
}

type Line = 'people' | 'vehicles' | 'equipment'

export const operationsApi = {
  list: (year?: number) => apiClient.get<OperationListRow[]>('/operations/', { params: year ? { year } : {} }),
  get: (id: number) => apiClient.get<Operation>(`/operations/${id}/`),
  create: (data: Partial<Operation>) => apiClient.post<Operation>('/operations/', data),
  update: (id: number, data: Partial<Operation> & { reason?: string }) => apiClient.patch<Operation>(`/operations/${id}/`, data),
  remove: (id: number) => apiClient.delete(`/operations/${id}/`),
  addLine: (id: number, line: Line, data: Record<string, unknown>) => apiClient.post<Operation>(`/operations/${id}/${line}/`, data),
  updateLine: (id: number, line: Line, lineId: number, data: Record<string, unknown>) =>
    apiClient.patch<Operation>(`/operations/${id}/${line}/${lineId}/`, data),
  removeLine: (id: number, line: Line, lineId: number, reason = '') =>
    apiClient.delete<Operation>(`/operations/${id}/${line}/${lineId}/`, { data: reason ? { reason } : {} }),
  diary: (id: number, data: Partial<DiaryEntry> & { reason?: string }) => apiClient.post<Operation>(`/operations/${id}/diary/`, data),
  confirm: (id: number, people?: number[]) => apiClient.post<Operation>(`/operations/${id}/confirm/`, people ? { people } : {}),
  finalize: (id: number, confirmAll: boolean) => apiClient.post<Operation>(`/operations/${id}/finalize/`, { confirm_all: confirmAll }),
  openForMe: () => apiClient.get<OpenOperation[]>('/operations/open-for-me/'),
  checkIn: (id: number, data: Record<string, unknown>) => apiClient.post<OperationPerson>(`/operations/${id}/check-in/`, data),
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
