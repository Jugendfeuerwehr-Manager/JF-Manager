import apiClient from './index'
import type { AssetForm } from '@/utils/assetForm'
import type {
  Asset,
  AssetDetail,
  AssetStatus,
  BatchAsset,
  BatchResult,
  DueFilters,
  ReportScan,
  DueRow,
  DueSummary,
  EquipmentGroup,
  EquipmentOverview,
  StockFacets,
  StorageRoomList,
  Article,
  ArticleSuggestion,
  TreeMode,
  TreeNode,
  VehicleLogEntry,
  AssetSetData,
  WorkOrder,
  WorkPackage,
  AssetRef,
  CylinderFill,
  Workshop,
  WorkshopBoard,
  VehicleRow,
  FileRow,
  Inspection,
  InspectionDetail,
  InspectionTypeOption,
  InspectionTypeRecord,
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

/** Der Client sendet sonst JSON und wandelt FormData dabei um – die Datei käme nicht an. */
const MULTIPART = { headers: { 'Content-Type': 'multipart/form-data' } }

export interface BatchPayload {
  date: string
  place?: string
  mark_defect?: boolean
  items: { asset: number; type: number; result: 'passed' | 'failed'; notes?: string; values?: Record<string, string | boolean> }[]
}

export const equipmentApi = {
  overview: () => apiClient.get<EquipmentOverview>('/equipment/overview/'),
  rooms: () => apiClient.get<StorageRoomList>('/equipment/rooms/'),
  set: (id: number) => apiClient.get<AssetSetData>(`/equipment/sets/${id}/`),
  setLookup: (code: string) => apiClient.get<AssetSetData>('/equipment/sets/lookup/', { params: { code } }),
  createSet: (data: { name: string; barcode?: string; assets: number[] }) => apiClient.post<AssetSetData>('/equipment/sets/', data),
  updateSet: (id: number, data: { name?: string; barcode?: string; notes?: string; add?: number[]; remove?: number[] }) =>
    apiClient.patch<AssetSetData>(`/equipment/sets/${id}/`, data),
  deleteSet: (id: number) => apiClient.delete(`/equipment/sets/${id}/`),
  swapSetMember: (id: number, data: { out: number; in: number; status?: '' | 'ready' | 'defect' | 'workshop'; location?: string }) =>
    apiClient.post<AssetSetData>(`/equipment/sets/${id}/swap/`, data),
  sets: () => apiClient.get<AssetSetData[]>('/equipment/sets/'),
  assignSet: (id: number, member: number, date?: string) =>
    apiClient.post<{ changed: number[]; skipped: number[] }>(`/equipment/sets/${id}/assign/`, { member, ...(date ? { date } : {}) }),
  releaseSet: (id: number) => apiClient.post<{ changed: number[]; skipped: number[] }>(`/equipment/sets/${id}/release/`),
  setInspect: (id: number, data: { code: string; date: string; result: 'passed' | 'failed'; place?: string; notes?: string }) =>
    apiClient.post<{ results: { asset: number; status: 'recorded' | 'skipped' | 'error'; error?: string }[]; recorded: number }>(`/equipment/sets/${id}/inspect/`, data),
  workshops: () => apiClient.get<{ workshops: Workshop[]; may_manage: boolean }>('/equipment/workshops/'),
  board: (id: number) => apiClient.get<WorkshopBoard>(`/equipment/workshops/${id}/board/`),
  saveWorkshop: (w: Partial<Workshop>) =>
    w.id ? apiClient.patch<Workshop>(`/equipment/workshops/${w.id}/`, w) : apiClient.post<Workshop>('/equipment/workshops/', w),
  deleteWorkshop: (id: number, force = false) => apiClient.delete(`/equipment/workshops/${id}/`, { params: force ? { force: '1' } : {} }),
  intake: (assets: number[], workshop?: number, title?: string) =>
    apiClient.post<{ results: { asset: number; status: 'done' | 'error'; error?: string; workshop?: string; station?: string }[]; done: number }>(
      '/equipment/workshops/intake/', { assets, workshop, title }
    ),
  createOrder: (data: { asset: number; workshop?: number; station?: number; source?: 'manual' | 'defect'; title?: string; notes?: string; planned_for?: string | null }) =>
    apiClient.post<WorkOrder>('/equipment/work-orders/', data),
  updateOrder: (id: number, data: { station?: number; title?: string; notes?: string; planned_for?: string | null; position?: number }) =>
    apiClient.patch<WorkOrder>(`/equipment/work-orders/${id}/`, data),
  deleteOrder: (id: number) => apiClient.delete(`/equipment/work-orders/${id}/`),
  packages: (workshop?: number) =>
    apiClient.get<{ today: string; packages: WorkPackage[] }>('/equipment/work-orders/packages/', { params: workshop ? { workshop } : {} }),
  planOrders: (orders: number[], plannedFor: string | null) =>
    apiClient.post<{ changed: number }>('/equipment/work-orders/plan/', { orders, planned_for: plannedFor }),
  moveOrders: (orders: number[], station: number) => apiClient.post<{ changed: number }>('/equipment/work-orders/move/', { orders, station }),
  replacementCandidates: (order: number) =>
    apiClient.get<(AssetRef & { place_label: string })[]>(`/equipment/work-orders/${order}/replacement-candidates/`),
  setReplacement: (order: number, asset: number) => apiClient.post<WorkOrder>(`/equipment/work-orders/${order}/replacement/`, { asset }),
  swapBack: (order: number) => apiClient.post<WorkOrder>(`/equipment/work-orders/${order}/swap-back/`),
  swapBacks: () => apiClient.get<WorkOrder[]>('/equipment/work-orders/swap-backs/'),
  recall: (assets: number[], title: string) =>
    apiClient.post<{ blocked: number; without_workshop: AssetRef[] }>('/equipment/work-orders/recall/', { assets, title }),
  fills: (asset: number) => apiClient.get<Paginated<CylinderFill>>('/equipment/fills/', { params: { asset } }),
  addFills: (data: { assets: number[]; pressure: number; visual_ok: boolean; notes?: string }) => apiClient.post<CylinderFill[]>('/equipment/fills/', data),
  vehicleLog: (vehicle: number) => apiClient.get<VehicleLogEntry[]>('/equipment/vehicle-log/', { params: { vehicle } }),
  addVehicleLog: (entry: Partial<VehicleLogEntry>) => apiClient.post<VehicleLogEntry>('/equipment/vehicle-log/', entry),
  updateVehicleLog: (id: number, entry: Partial<VehicleLogEntry>) => apiClient.patch<VehicleLogEntry>(`/equipment/vehicle-log/${id}/`, entry),
  deleteVehicleLog: (id: number) => apiClient.delete(`/equipment/vehicle-log/${id}/`),
  tree: (mode: TreeMode) => apiClient.get<TreeNode[]>('/equipment/assets/tree/', { params: { mode } }),
  articles: (group?: string) => apiClient.get<Article[]>('/equipment/articles/', { params: group ? { group } : {} }),
  article: (id: number) => apiClient.get<Article>(`/equipment/articles/${id}/`),
  saveArticle: (article: Partial<Article>) =>
    article.id
      ? apiClient.patch<Article & { updated_assets: number }>(`/equipment/articles/${article.id}/`, article)
      : apiClient.post<Article>('/equipment/articles/', article),
  deleteArticle: (id: number) => apiClient.delete(`/equipment/articles/${id}/`),
  articleSuggestions: () => apiClient.get<{ items: ArticleSuggestion[]; may_manage: boolean }>('/equipment/articles/suggestions/'),
  adoptArticles: (keys?: string[]) => apiClient.post<{ created: number; linked: number }>('/equipment/articles/adopt/', keys ? { keys } : {}),
  assignArticle: (id: number, assets: number[]) =>
    apiClient.post<{ results: { asset: number; status: 'done' | 'error'; error?: string }[]; done: number }>(`/equipment/articles/${id}/assign/`, { assets }),
  /** Standorte, die nur als Text an Stücken stehen, als Lagerorte der Inventarverwaltung anlegen. */
  adoptRooms: (names: string[]) => apiClient.post<{ created: number }>('/equipment/rooms/adopt/', { names }),
  storeInRoom: (id: number, assets: number[]) =>
    apiClient.post<{ results: { asset: number; status: 'done' | 'error'; error?: string }[]; done: number }>(`/equipment/rooms/${id}/store/`, { assets }),
  vehicles: () => apiClient.get<VehicleRow[]>('/equipment/vehicles/'),
  facets: (filters: Record<string, string | number | undefined> = {}) =>
    apiClient.get<StockFacets>('/equipment/assets/facets/', { params: params(filters) }),
  bulk: (payload: { assets: number[]; action: 'load' | 'status' | 'retire'; vehicle?: number | null; compartment?: string; status?: AssetStatus; date?: string; reason?: string }) =>
    apiClient.post<{ results: { asset: number; status: 'done' | 'error'; error?: string }[]; done: number }>('/equipment/assets/bulk/', payload),
  loadCheck: (vehicleId: number, payload: { missing: number[]; notes?: string }) =>
    apiClient.post<{ inspection: Inspection; missing: number }>(`/equipment/assets/${vehicleId}/load-check/`, payload),
  batchRows: (assets: number[]) => apiClient.post<BatchAsset[]>('/equipment/assets/batch-rows/', { assets }),
  inspectBatch: (payload: BatchPayload) => apiClient.post<BatchResult>('/equipment/assets/inspect-batch/', payload),
  scanReport: (file: File, group?: string) => {
    const form = new FormData()
    form.append('file', file)
    if (group) form.append('group', group)
    return apiClient.post<ReportScan>('/equipment/reports/', form, MULTIPART)
  },
  matchReport: (id: number, codes: string[], group?: string) =>
    apiClient.post<ReportScan>(`/equipment/reports/${id}/match/`, { codes, group }),
  recordReport: (id: number, payload: BatchPayload) => apiClient.post<BatchResult>(`/equipment/reports/${id}/record/`, payload),
  types: (group?: string) => apiClient.get<InspectionTypeRecord[]>('/equipment/inspection-types/', { params: group ? { group } : {} }),
  saveType: (data: Partial<InspectionTypeRecord> & { id?: number }) =>
    data.id
      ? apiClient.patch<InspectionTypeRecord>(`/equipment/inspection-types/${data.id}/`, data)
      : apiClient.post<InspectionTypeRecord>('/equipment/inspection-types/', data),
  deleteType: (id: number) => apiClient.delete(`/equipment/inspection-types/${id}/`),
  inspection: (id: number) => apiClient.get<InspectionDetail>(`/equipment/inspections/${id}/`),
  uploadInspectionFiles: (id: number, files: File[]) => {
    const form = new FormData()
    files.forEach((file) => form.append('file', file))
    return apiClient.post<{ attachments: FileRow[] }>(`/equipment/inspections/${id}/attachments/`, form, MULTIPART)
  },
  removeInspectionFile: (id: number, fileId: number) =>
    apiClient.delete<{ attachments: FileRow[] }>(`/equipment/inspections/${id}/attachments/${fileId}/`),
  assetFiles: (id: number) => apiClient.get<FileRow[]>(`/equipment/assets/${id}/attachments/`),
  uploadAssetFiles: (id: number, files: File[]) => {
    const form = new FormData()
    files.forEach((file) => form.append('file', file))
    return apiClient.post<{ attachments: FileRow[] }>(`/equipment/assets/${id}/attachments/`, form, MULTIPART)
  },
  removeAssetFile: (id: number, fileId: number) =>
    apiClient.delete<{ attachments: FileRow[] }>(`/equipment/assets/${id}/attachments/${fileId}/`),
  /** Bild und Dokumente am Artikel (nur JF Manager). */
  articleFiles: (id: number) => apiClient.get<FileRow[]>(`/equipment/articles/${id}/attachments/`),
  uploadArticleFiles: (id: number, files: File[], asImage = false) => {
    const form = new FormData()
    files.forEach((file) => form.append('file', file))
    if (asImage) form.append('as_image', '1')
    return apiClient.post<{ created: number[]; attachments: FileRow[] }>(`/equipment/articles/${id}/attachments/`, form, MULTIPART)
  },
  removeArticleFile: (id: number, fileId: number) =>
    apiClient.delete<{ attachments: FileRow[] }>(`/equipment/articles/${id}/attachments/${fileId}/`),
  setArticleImage: (id: number, attachment: number | null) =>
    apiClient.post<{ image_id: number | null }>(`/equipment/articles/${id}/image/`, { attachment }),
  articleImage: (id: number, fileId: number) =>
    apiClient.get<Blob>(`/equipment/articles/${id}/attachments/${fileId}/`, { responseType: 'blob' }),
  groups: () => apiClient.get<EquipmentGroup[]>('/equipment/groups/'),
  updateGroup: (id: number, data: { name?: string; sort_order?: number }) => apiClient.patch<EquipmentGroup>(`/equipment/groups/${id}/`, data),
  reorderGroups: (ids: number[]) => apiClient.post('/equipment/groups/reorder/', { ids }),
  assets: (filters: Record<string, string | number | undefined> = {}) =>
    apiClient.get<Paginated<Asset>>('/equipment/assets/', { params: params(filters) }),
  asset: (id: number) => apiClient.get<AssetDetail>(`/equipment/assets/${id}/`),
  lookup: (code: string) => apiClient.get<AssetDetail>('/equipment/assets/lookup/', { params: { code } }),
  assign: (id: number, member: number, date?: string) =>
    apiClient.post<AssetDetail>(`/equipment/assets/${id}/assign/`, { member, ...(date ? { date } : {}) }),
  /** ``single``: nur dieses Stück, auch wenn es zu einem Set gehört. */
  repair: (id: number, data: { title: string; date: string; place?: string; notes?: string; done?: boolean }) =>
    apiClient.post<AssetDetail>(`/equipment/assets/${id}/repair/`, data),
  release: (id: number, single = false) => apiClient.post<AssetDetail>(`/equipment/assets/${id}/release/`, single ? { single: true } : {}),
  update: (id: number, data: Partial<AssetForm> & { status?: AssetStatus; details?: Record<string, unknown>; fuel_pin?: string }) =>
    apiClient.patch<AssetDetail>(`/equipment/assets/${id}/`, data),
  /** Tank-PIN nur auf Abruf (wird nicht mit dem Fahrzeug geladen). */
  fuelPin: (id: number) => apiClient.get<{ fuel_pin: string }>(`/equipment/assets/${id}/fuel-pin/`),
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
