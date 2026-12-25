import apiClient from './index'
import type { RecentResponse, SearchPreview, SearchReference, SearchRequest, SearchResponse } from '@/types/search'

/** POST although nothing changes: names stay out of addresses and server logs. */
export const searchApi = {
  search: (request: SearchRequest, signal?: AbortSignal) =>
    apiClient.post<SearchResponse>('/search/', request, { signal }),
  preview: (reference: SearchReference, department: number | null, signal?: AbortSignal) =>
    apiClient.post<SearchPreview>('/search/preview/', { kind: reference.kind, id: reference.id, department }, { signal }),
  recent: (items: SearchReference[], department: number | null) =>
    apiClient.post<RecentResponse>('/search/recent/', { items, department }),
}
