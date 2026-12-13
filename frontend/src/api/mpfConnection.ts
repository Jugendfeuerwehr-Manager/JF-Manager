import apiClient from './index'

export interface ConnectorDeviceRow {
  id: number
  name: string
  status: 'active' | 'revoked'
  cert_fingerprint: string
  cert_not_after: string
  protocol_version: number | null
  connector_version: string
  schema_state: string
  schema_version: string
  schema_details: string[]
  last_seen_at: string | null
  last_acked_seq: number
  created_at: string
  connected: boolean
}

export interface ConnectorStatus {
  job: { id: number; name: string; enabled: boolean }
  devices: ConnectorDeviceRow[]
  connected: boolean
  outbox: { pending: number; oldest_pending_at: string | null; sent_24h: number }
  accounts_waiting: number
  sessions: { connected_at: string; disconnected_at: string | null; reason: string; device: string }[]
  outages: { from: string; to: string | null; minutes: number; reason: string; ongoing: boolean }[]
  conflicts: SyncConflictRow[]
}

export interface SyncConflictRow {
  id: number
  entity: string
  label: string
  field: string
  base: string
  mpf: string
  jfm: string
  detected_at: string
  decision: '' | 'mpf' | 'jfm'
  decided_at: string | null
}

interface JobListResponse { results?: { id: number; name: string; provider: string }[] }

/** MPF-Anbindung: Abgleich anlegen, Connector koppeln, Zustand ansehen. */
export const mpfConnectionApi = {
  async job(): Promise<{ id: number; name: string } | null> {
    const { data } = await apiClient.get<JobListResponse | { id: number; name: string; provider: string }[]>('/sync-jobs/', {
      // Leer statt aktiver Abteilung: die Anbindung gilt für die ganze Organisation (department = NULL).
      params: { provider: 'mpf', department: '' },
    })
    const list = Array.isArray(data) ? data : (data.results ?? [])
    return list.find((j) => j.provider === 'mpf') ?? null
  },
  create: (name: string) =>
    apiClient.post<{ id: number; name: string }>('/sync-jobs/', { name, provider: 'mpf', scope: 'organization', run_mode: 'manual' }),
  status: (jobId: number) => apiClient.get<ConnectorStatus>(`/sync-jobs/${jobId}/connector-status/`),
  token: (jobId: number) => apiClient.post<{ token: string; expires_at: string }>(`/sync-jobs/${jobId}/connector-token/`, {}),
  decide: (jobId: number, conflictId: number, take: 'mpf' | 'jfm') =>
    apiClient.post<SyncConflictRow>(`/sync-jobs/${jobId}/conflicts/${conflictId}/decide/`, { take }),
  revoke: (jobId: number, deviceId: number) => apiClient.post(`/sync-jobs/${jobId}/connector-devices/${deviceId}/revoke/`, {}),
  leading: (jobId: number) => apiClient.get<LeadingModules>(`/sync-jobs/${jobId}/leading-modules/`),
  setLeading: (jobId: number, modules: string[]) => apiClient.post<LeadingModules>(`/sync-jobs/${jobId}/leading-modules/`, { modules }),
}

/** Ablösung: im JF Manager führende MPF-Module (dort nur noch lesen). */
export interface LeadingModules {
  modules: string[]
  applied: { modules?: Record<string, { rows: number; users: number }>; at?: string }
  available: { code: string; label: string }[]
}
