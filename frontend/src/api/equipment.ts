import apiClient from './index'
import type { AssetForm } from '@/utils/assetForm'
import type {
  Asset,
  AssetDetail,
  AssetStatus,
  DueFilters,
  DueRow,
  DueSummary,
  EquipmentGroup,
  Inspection,
  InspectionTypeOption,
  InspectPayload,
  Paginated,
} from '@/types/equipment'

/** Query parameters: empty values are left out; arrays repeat the key (``type=a&type=b``). */
function params(filters: DueFilters & Record<string, unknown>) {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(filters)) {
    if (value === undefined || value === null || value === '') continue
    if (Array.isArray(value)) value.forEach((v) => search.append(key, String(v)))
    else search.append(key, String(value))
  }
  return search
}

export const equipmentApi = {
  groups: () => apiClient.get<EquipmentGroup[]>('/equipment/groups/'),
  assets: (filters: Record<string, string | number | undefined> = {}) =>
    apiClient.get<Paginated<Asset>>('/equipment/assets/', { params: params(filters) }),
  asset: (id: number) => apiClient.get<AssetDetail>(`/equipment/assets/${id}/`),
  lookup: (code: string) => apiClient.get<AssetDetail>('/equipment/assets/lookup/', { params: { code } }),
  assign: (id: number, member: number, date?: string) =>
    apiClient.post<AssetDetail>(`/equipment/assets/${id}/assign/`, { member, ...(date ? { date } : {}) }),
  release: (id: number) => apiClient.post<AssetDetail>(`/equipment/assets/${id}/release/`),
  update: (id: number, data: Partial<AssetForm> & { status?: AssetStatus }) => apiClient.patch<AssetDetail>(`/equipment/assets/${id}/`, data),
  /** Neues Stück; mit ``copy_from`` „wie Stück X“ (übrige Angaben kommen von der Vorlage). */
  create: (data: Partial<AssetForm> & { group?: string; department?: number | null; copy_from?: number }) =>
    apiClient.post<AssetDetail>('/equipment/assets/', data),
  retire: (id: number, data: { date?: string; reason?: string }) => apiClient.post<AssetDetail>(`/equipment/assets/${id}/retire/`, data),
  reactivate: (id: number) => apiClient.post<AssetDetail>(`/equipment/assets/${id}/reactivate/`),
  due: (filters: DueFilters, limit = 200, offset = 0) =>
    apiClient.get<Paginated<DueRow>>('/equipment/due/', { params: params({ ...filters, limit, offset }) }),
  dueSummary: (filters: DueFilters) => apiClient.get<DueSummary>('/equipment/due/summary/', { params: params({ ...filters }) }),
  exportCsv: (filters: DueFilters) =>
    apiClient.get<Blob>('/equipment/due/export/', { params: params({ ...filters }), responseType: 'blob' }),
  inspectionTypes: (id: number) => apiClient.get<InspectionTypeOption[]>(`/equipment/assets/${id}/inspection-types/`),
  inspect: (id: number, payload: InspectPayload) =>
    apiClient.post<AssetDetail & { recorded: Inspection }>(`/equipment/assets/${id}/inspect/`, payload),
  inspectBulk: (payload: { assets: number[]; code: string; date: string; result: 'passed' | 'failed'; place?: string; notes?: string }) =>
    apiClient.post<{ results: { asset: number; status: 'recorded' | 'error'; error?: string }[]; recorded: number }>(
      '/equipment/assets/inspect-bulk/',
      payload
    ),
}
