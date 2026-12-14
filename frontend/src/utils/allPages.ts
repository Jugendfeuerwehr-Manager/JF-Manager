import type { PaginatedResponse } from '@/types/common'

interface PageParams {
  limit?: number
  offset?: number
}

/**
 * Load every page of a paginated list and return one response with all rows.
 *
 * Lists that feed totals (stock, locations) must be complete: a single page
 * silently cut the stock at 100 rows. An explicit `offset` asks for one page
 * only and is passed through unchanged.
 */
export async function collectAllPages<T, P extends PageParams>(
  fetchPage: (params: P) => Promise<{ data: PaginatedResponse<T> }>,
  params: P = {} as P,
  pageSize = 500,
): Promise<PaginatedResponse<T>> {
  if (params.offset !== undefined) return (await fetchPage(params)).data
  const limit = params.limit ?? pageSize
  const first = (await fetchPage({ ...params, limit, offset: 0 })).data
  const results = [...first.results]
  while (results.length < first.count) {
    const page = (await fetchPage({ ...params, limit, offset: results.length })).data
    if (page.results.length === 0) break
    results.push(...page.results)
  }
  return { count: first.count, next: null, previous: null, results }
}
