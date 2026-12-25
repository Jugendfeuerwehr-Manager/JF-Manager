import apiClient from './index'
import type { CodeResponse, RecentResponse, SearchPreview, SearchReference, SearchRequest, SearchResponse } from '@/types/search'

/** POST although nothing changes: names stay out of addresses and server logs. */
export const searchApi = {
  search: (request: SearchRequest, signal?: AbortSignal) =>
    apiClient.post<SearchResponse>('/search/', request, { signal }),
  preview: (reference: SearchReference, department: number | null, signal?: AbortSignal) =>
    apiClient.post<SearchPreview>('/search/preview/', { kind: reference.kind, id: reference.id, department }, { signal }),
  /** Records that carry exactly the scanned code. */
  byCode: (code: string, department: number | null) =>
    apiClient.post<CodeResponse>('/search/code/', { code, department }),
  recent: (items: SearchReference[], department: number | null) =>
    apiClient.post<RecentResponse>('/search/recent/', { items, department }),
}
