import apiClient from './index'
import type {
  CatalogArticle,
  LocationLabel,
  LookupResult,
  PaginatedResponse,
  PositionParams,
  RecordedLine,
  RecordStep,
  ResolvePayload,
  ReviewStatus,
  StockCount,
  StockCountArticle,
  StockCountCreate,
  StockCountDetail,
  StockCountPosition,
} from '@/types/stocktaking'

const base = '/inventory/stock-counts/'
const url = (id: number, path = '') => `${base}${id}/${path}`

export const stocktakingApi = {
  list: (params?: { status?: string; limit?: number }) =>
    apiClient.get<PaginatedResponse<StockCount>>(base, { params }),
  get: (id: number) => apiClient.get<StockCountDetail>(url(id)),
  create: (data: StockCountCreate) => apiClient.post<StockCount>(base, data),
  positions: (id: number, params: PositionParams) =>
    apiClient.get<PaginatedResponse<StockCountPosition>>(url(id, 'positions/'), { params: { limit: 1000, ...params } }),
  articles: (id: number, params?: { search?: string }) =>
    apiClient.get<PaginatedResponse<StockCountArticle>>(url(id, 'articles/'), { params: { limit: 1000, ...params } }),
  catalog: (id: number, params: { search?: string; items?: string; limit?: number }) =>
    apiClient.get<PaginatedResponse<CatalogArticle>>(url(id, 'catalog/'), { params: { limit: 50, ...params } }),
  lookup: (id: number, code: string) => apiClient.get<LookupResult>(url(id, 'lookup/'), { params: { code } }),
  record: (id: number, step: RecordStep) => apiClient.post<RecordedLine>(url(id, 'record/'), step),
  completeArea: (id: number, areaId: number) => apiClient.post(url(id, `areas/${areaId}/complete/`)),
  reopenArea: (id: number, areaId: number) => apiClient.post(url(id, `areas/${areaId}/reopen/`)),
  assignArea: (id: number, areaId: number, takeOver: boolean) =>
    apiClient.post(url(id, `areas/${areaId}/assign/`), { take_over: takeOver }),
  completeArticle: (id: number, itemId: number) => apiClient.post(url(id, `articles/${itemId}/complete/`)),
  reopenArticle: (id: number, itemId: number) => apiClient.post(url(id, `articles/${itemId}/reopen/`)),
  assignArticle: (id: number, itemId: number, takeOver: boolean) =>
    apiClient.post(url(id, `articles/${itemId}/assign/`), { take_over: takeOver }),
  setReviewStatus: (id: number, lineId: number, status: ReviewStatus) =>
    apiClient.post<RecordedLine>(url(id, `lines/${lineId}/review-status/`), { review_status: status }),
  resolve: (id: number, lineId: number, data: ResolvePayload) =>
    apiClient.post<RecordedLine>(url(id, `lines/${lineId}/resolve/`), data),
  book: (id: number) => apiClient.post<StockCount>(url(id, 'book/')),
  cancel: (id: number) => apiClient.post<StockCount>(url(id, 'cancel/')),
  remove: (id: number) => apiClient.delete<void>(url(id)),
  locationLabels: (id: number) =>
    apiClient.get<PaginatedResponse<LocationLabel>>(url(id, 'location-labels/'), { params: { limit: 1000 } }),
}
