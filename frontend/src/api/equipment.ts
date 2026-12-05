import apiClient from './index'
import type { Asset, AssetDetail, DueFilters, DueRow, DueSummary, EquipmentGroup, Paginated } from '@/types/equipment'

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
  update: (id: number, data: Partial<Pick<Asset, 'status' | 'location' | 'compartment' | 'size' | 'barcode' | 'inventory_number' | 'notes'>>) =>
    apiClient.patch<AssetDetail>(`/equipment/assets/${id}/`, data),
  due: (filters: DueFilters, limit = 200, offset = 0) =>
    apiClient.get<Paginated<DueRow>>('/equipment/due/', { params: params({ ...filters, limit, offset }) }),
  dueSummary: (filters: DueFilters) => apiClient.get<DueSummary>('/equipment/due/summary/', { params: params({ ...filters }) }),
  exportCsv: (filters: DueFilters) =>
    apiClient.get<Blob>('/equipment/due/export/', { params: params({ ...filters }), responseType: 'blob' }),
}
