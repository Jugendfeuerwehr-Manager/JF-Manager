import apiClient from './index'

export interface ValueListInfo {
  key: string
  label: string
  section: string
  used_in: string
  asset_group: string | null
  asset_field: string | null
  count?: number
}
export interface ValueListValue { id: number; list_key: string; value: string; sort_order: number; used?: number | null }

export const catalogsApi = {
  lists: () => apiClient.get<ValueListInfo[]>('/catalogs/values/lists/'),
  values: (key: string) => apiClient.get<{ list: ValueListInfo; values: ValueListValue[] }>('/catalogs/values/', { params: { list: key } }),
  add: (key: string, value: string) => apiClient.post<ValueListValue>('/catalogs/values/', { list_key: key, value }),
  rename: (id: number, value: string, applyToAssets: boolean) =>
    apiClient.patch<ValueListValue & { assets_changed: number }>(`/catalogs/values/${id}/`, { value, apply_to_assets: applyToAssets }),
  remove: (id: number) => apiClient.delete(`/catalogs/values/${id}/`),
  reorder: (ids: number[]) => apiClient.post('/catalogs/values/reorder/', { ids }),
  suggestions: (keys: string[]) =>
    apiClient.get<Record<string, string[]>>('/catalogs/values/suggestions/', { params: { keys: keys.join(',') } }),
}
