import apiClient from './index'
import type { PermissionCatalog } from '@/types/permission-catalog'

export const permissionCatalogApi = {
  get: () => apiClient.get<PermissionCatalog>('/permission-catalog/'),
}
