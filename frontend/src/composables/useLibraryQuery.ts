import { computed, ref, watch } from 'vue'
import { useRoute, useRouter, type LocationQuery } from 'vue-router'
import type {
  LibraryDurationBucket,
  LibraryOrdering,
  LibraryOriginFilter,
  LibraryQuery,
  LibraryUsageFilter,
} from '@/types/training'

export const LIBRARY_PAGE_SIZE = 24

export const DURATION_LABELS: Record<LibraryDurationBucket, string> = {
  short: 'bis 15 Min.',
  medium: '16–30 Min.',
  long: '31–60 Min.',
  xlong: 'über 60 Min.',
}
export const USAGE_LABELS: Record<LibraryUsageFilter, string> = {
  unused: 'Noch nie verwendet',
  stale: 'Länger als 6 Monate nicht',
}
export const ORIGIN_LABELS: Record<LibraryOriginFilter, string> = {
  own: 'Eigene Bausteine',
  imported: 'Importiert',
}
export const ORDERING_OPTIONS: Array<{ value: LibraryOrdering; label: string }> = [
  { value: '-last_used_date', label: 'Zuletzt verwendet' },
  { value: '-usage_count', label: 'Am häufigsten verwendet' },
  { value: 'title', label: 'Titel A–Z' },
  { value: '-created_at', label: 'Neueste zuerst' },
  { value: 'default_duration_minutes', label: 'Dauer' },
]

export type LibraryView = 'grid' | 'list'

function list(value: LocationQuery[string] | undefined): string[] {
  if (value === undefined || value === null) return []
  return (Array.isArray(value) ? value : [value]).filter((entry): entry is string => !!entry)
}

function pick<T extends string>(values: string[], allowed: readonly T[]): T[] {
  return values.filter((value): value is T => (allowed as readonly string[]).includes(value))
}

function first(value: LocationQuery[string] | undefined): string {
  return list(value)[0] ?? ''
}

/**
 * Library search state, kept in the URL so a search can be shared and the
 * back button works. Unknown values from the URL are dropped.
 */
export function useLibraryQuery() {
  const route = useRoute()
  const router = useRouter()

  const search = ref('')
  const category = ref<number | null>(null)
  const tags = ref<number[]>([])
  const duration = ref<LibraryDurationBucket[]>([])
  const usage = ref<LibraryUsageFilter[]>([])
  const origin = ref<LibraryOriginFilter[]>([])
  const ordering = ref<LibraryOrdering>('-last_used_date')
  const page = ref(1)
  const view = ref<LibraryView>('grid')

  function read(query: LocationQuery) {
    search.value = first(query.q)
    const categoryId = Number(first(query.category))
    category.value = Number.isInteger(categoryId) && categoryId > 0 ? categoryId : null
    tags.value = list(query.tag).map(Number).filter((id) => Number.isInteger(id) && id > 0)
    duration.value = pick(list(query.duration), Object.keys(DURATION_LABELS) as LibraryDurationBucket[])
    usage.value = pick(list(query.usage), Object.keys(USAGE_LABELS) as LibraryUsageFilter[])
    origin.value = pick(list(query.origin), Object.keys(ORIGIN_LABELS) as LibraryOriginFilter[])
    const order = first(query.sort)
    ordering.value = ORDERING_OPTIONS.some((option) => option.value === order) ? (order as LibraryOrdering) : '-last_used_date'
    const pageNumber = Number(first(query.page))
    page.value = Number.isInteger(pageNumber) && pageNumber > 0 ? pageNumber : 1
    view.value = first(query.view) === 'list' ? 'list' : 'grid'
  }

  read(route.query)

  const apiQuery = computed<LibraryQuery>(() => ({
    search: search.value.trim() || undefined,
    category: category.value,
    tag: tags.value,
    duration: duration.value,
    usage: usage.value,
    origin: origin.value,
    ordering: ordering.value,
    limit: LIBRARY_PAGE_SIZE,
    offset: (page.value - 1) * LIBRARY_PAGE_SIZE,
  }))

  const filterCount = computed(
    () => (category.value ? 1 : 0) + tags.value.length + duration.value.length + usage.value.length + origin.value.length,
  )

  function routeQuery(): LocationQuery {
    const query: LocationQuery = { ...route.query }
    const set = (key: string, value: string | string[] | null) => {
      if (value === null || value.length === 0) delete query[key]
      else query[key] = value
    }
    set('q', search.value.trim() || null)
    set('category', category.value ? String(category.value) : null)
    set('tag', tags.value.map(String))
    set('duration', duration.value)
    set('usage', usage.value)
    set('origin', origin.value)
    set('sort', ordering.value === '-last_used_date' ? null : ordering.value)
    set('page', page.value > 1 ? String(page.value) : null)
    set('view', view.value === 'list' ? 'list' : null)
    return query
  }

  // Any filter change starts again on page 1.
  watch([search, category, tags, duration, usage, origin, ordering], () => { page.value = 1 })
  watch([search, category, tags, duration, usage, origin, ordering, page, view], () => {
    void router.replace({ query: routeQuery() })
  })

  function reset() {
    search.value = ''
    category.value = null
    tags.value = []
    duration.value = []
    usage.value = []
    origin.value = []
  }

  return { search, category, tags, duration, usage, origin, ordering, page, view, apiQuery, filterCount, reset }
}
