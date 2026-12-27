import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import type { AxiosError } from 'axios'
import { stocktakingApi } from '@/api/stocktaking'
import { locationsApi } from '@/api/inventory'
import type { StorageLocation } from '@/types/inventory'
import { getApiErrorMessage } from '@/utils/apiError'
import { cachedLoader } from '@/utils/responseCache'
import type {
  CatalogArticle,
  LocationLabel,
  LookupResult,
  PositionParams,
  RecordStep,
  ResolvePayload,
  ReviewStatus,
  StockCount,
  StockCountArticle,
  StockCountCreate,
  StockCountDetail,
  StockCountPosition,
} from '@/types/stocktaking'

/** Same identity the backend uses for a position: location, article without sizes, size. */
export function positionKey(location: number, item: number | null, itemVariant: number | null): string {
  return `${location}-${itemVariant ? 0 : item ?? 0}-${itemVariant ?? 0}`
}

function stepKey(step: Pick<RecordStep, 'location' | 'item' | 'item_variant'>): string {
  return positionKey(step.location, step.item ?? null, step.item_variant ?? null)
}

function newOperationKey(): string {
  if (typeof crypto.randomUUID === 'function') return crypto.randomUUID()
  return Array.from(crypto.getRandomValues(new Uint8Array(16)), b => b.toString(16).padStart(2, '0')).join('')
}

const queueStorageKey = (countId: number) => `jf-stocktaking-queue-${countId}`

function isNetworkProblem(error: unknown): boolean {
  const status = (error as AxiosError).response?.status
  return status === undefined || status >= 500
}

function isCountableFor(location: StorageLocation, departmentId: number | null): boolean {
  if (departmentId === null) return false
  if (location.department === null || location.department === departmentId) return true
  return (location.shared_with ?? []).includes(departmentId)
}

export const useStocktakingStore = defineStore('stocktaking', () => {
  const counts = ref<StockCount[]>([])
  const current = ref<StockCountDetail | null>(null)
  const positions = ref<StockCountPosition[]>([])
  const articles = ref<StockCountArticle[]>([])
  const catalog = ref<Record<number, CatalogArticle>>({})
  const labels = ref<LocationLabel[]>([])
  const locations = ref<StorageLocation[]>([])
  const loading = ref(false)
  const saving = ref(false)
  const error = ref<string | null>(null)

  /** Server value per position key, plus locally queued steps on top. */
  const serverCounts = ref<Record<string, number | null>>({})
  const queue = ref<RecordStep[]>([])
  const syncing = ref(false)
  const offline = ref(false)

  const pendingSteps = computed(() => queue.value.length)

  function countedFor(key: string): number | null {
    let value = serverCounts.value[key] ?? null
    for (const step of queue.value) {
      if (stepKey(step) !== key) continue
      if (step.quantity !== null && step.quantity !== undefined) value = step.quantity
      else value = Math.max(0, (value ?? 0) + (step.delta ?? 0))
    }
    return value
  }

  function persistQueue() {
    if (!current.value) return
    localStorage.setItem(queueStorageKey(current.value.id), JSON.stringify(queue.value))
  }

  function restoreQueue(countId: number) {
    try {
      queue.value = JSON.parse(localStorage.getItem(queueStorageKey(countId)) ?? '[]') as RecordStep[]
    } catch {
      queue.value = []
    }
  }

  function absorb(rows: StockCountPosition[]) {
    for (const row of rows) {
      serverCounts.value[positionKey(row.location, row.item, row.item_variant)] = row.counted
    }
  }

  const loadCounts = cachedLoader({
    name: 'stockCounts',
    request: () => stocktakingApi.list({ limit: 100 }),
    apply: (data) => { counts.value = data.results },
    loading,
    error,
    message: 'Inventuren konnten nicht geladen werden.',
  })

  async function fetchCounts() {
    await loadCounts().catch(() => undefined)
  }

  async function createCount(data: StockCountCreate): Promise<StockCount | null> {
    saving.value = true
    error.value = null
    try {
      const created = (await stocktakingApi.create(data)).data
      counts.value = [created, ...counts.value]
      return created
    } catch (e) {
      error.value = getApiErrorMessage(e, 'Inventur konnte nicht angelegt werden.')
      return null
    } finally {
      saving.value = false
    }
  }

  async function loadCount(id: number, { quiet = false } = {}) {
    if (!quiet) loading.value = true
    error.value = null
    try {
      if (current.value?.id !== id) {
        positions.value = []
        serverCounts.value = {}
        restoreQueue(id)
      }
      current.value = (await stocktakingApi.get(id)).data
      void flush()
    } catch (e) {
      error.value = getApiErrorMessage(e, 'Inventur konnte nicht geladen werden.')
    } finally {
      loading.value = false
    }
  }

  async function loadPositions(params: PositionParams) {
    if (!current.value) return
    loading.value = true
    error.value = null
    try {
      positions.value = (await stocktakingApi.positions(current.value.id, params)).data.results
      absorb(positions.value)
    } catch (e) {
      error.value = getApiErrorMessage(e, 'Positionen konnten nicht geladen werden.')
    } finally {
      loading.value = false
    }
  }

  async function loadArticles(search = '') {
    if (!current.value) return
    error.value = null
    try {
      articles.value = (await stocktakingApi.articles(current.value.id, { search })).data.results
    } catch (e) {
      error.value = getApiErrorMessage(e, 'Artikel konnten nicht geladen werden.')
    }
  }

  async function loadCatalog(itemIds: number[]) {
    if (!current.value) return
    const missing = [...new Set(itemIds)].filter(id => !catalog.value[id])
    if (!missing.length) return
    try {
      const rows = (await stocktakingApi.catalog(current.value.id, { items: missing.join(','), limit: 200 })).data.results
      for (const row of rows) catalog.value[row.item] = row
    } catch (e) {
      error.value = getApiErrorMessage(e, 'Größen konnten nicht geladen werden.')
    }
  }

  async function searchCatalog(search: string): Promise<CatalogArticle[]> {
    if (!current.value || !search.trim()) return []
    try {
      const rows = (await stocktakingApi.catalog(current.value.id, { search: search.trim() })).data.results
      for (const row of rows) catalog.value[row.item] = row
      return rows
    } catch (e) {
      error.value = getApiErrorMessage(e, 'Suche fehlgeschlagen.')
      return []
    }
  }

  /** Count one step: shown at once, sent in order, kept on the device while offline. */
  function step(target: Omit<RecordStep, 'key'>) {
    queue.value.push({ ...target, key: newOperationKey() })
    persistQueue()
    void flush()
  }

  async function flush() {
    if (syncing.value || !current.value) return
    syncing.value = true
    const countId = current.value.id
    try {
      while (queue.value.length && current.value?.id === countId) {
        const next = queue.value[0]!
        try {
          const line = (await stocktakingApi.record(countId, next)).data
          serverCounts.value[stepKey(next)] = line.counted
          offline.value = false
        } catch (e) {
          if (isNetworkProblem(e)) {
            offline.value = true
            return
          }
          error.value = getApiErrorMessage(e, 'Zählschritt wurde abgelehnt.')
        }
        queue.value.shift()
        persistQueue()
      }
    } finally {
      syncing.value = false
    }
  }

  if (typeof window !== 'undefined') window.addEventListener('online', () => void flush())

  async function run(action: () => Promise<unknown>, fallback: string): Promise<boolean> {
    if (!current.value) return false
    saving.value = true
    error.value = null
    try {
      await action()
      return true
    } catch (e) {
      error.value = getApiErrorMessage(e, fallback)
      return false
    } finally {
      saving.value = false
    }
  }

  async function completeArea(areaId: number) {
    await flush()
    if (queue.value.length) {
      error.value = 'Noch nicht alle Zählschritte sind übertragen. Bitte Verbindung prüfen.'
      return false
    }
    const id = current.value!.id
    return run(() => stocktakingApi.completeArea(id, areaId), 'Bereich konnte nicht abgeschlossen werden.')
  }

  async function completeArticle(itemId: number) {
    await flush()
    if (queue.value.length) {
      error.value = 'Noch nicht alle Zählschritte sind übertragen. Bitte Verbindung prüfen.'
      return false
    }
    const id = current.value!.id
    return run(() => stocktakingApi.completeArticle(id, itemId), 'Artikel konnte nicht abgeschlossen werden.')
  }

  async function reopenArea(areaId: number) {
    const id = current.value!.id
    return run(() => stocktakingApi.reopenArea(id, areaId), 'Bereich konnte nicht wieder geöffnet werden.')
  }

  async function reopenArticle(itemId: number) {
    const id = current.value!.id
    return run(() => stocktakingApi.reopenArticle(id, itemId), 'Artikel konnte nicht wieder geöffnet werden.')
  }

  async function assignArea(areaId: number, takeOver: boolean) {
    const id = current.value!.id
    const done = await run(() => stocktakingApi.assignArea(id, areaId, takeOver), 'Zuteilung fehlgeschlagen.')
    if (done) await loadCount(id, { quiet: true })
    return done
  }

  async function assignArticle(itemId: number, takeOver: boolean) {
    const id = current.value!.id
    const done = await run(() => stocktakingApi.assignArticle(id, itemId, takeOver), 'Zuteilung fehlgeschlagen.')
    if (done) await loadArticles()
    return done
  }

  async function setReviewStatus(position: StockCountPosition, status: ReviewStatus) {
    if (!position.line) return false
    const id = current.value!.id
    const done = await run(() => stocktakingApi.setReviewStatus(id, position.line!, status), 'Status konnte nicht gesetzt werden.')
    if (done) position.review_status = status
    return done
  }

  async function resolve(position: StockCountPosition, data: ResolvePayload) {
    if (!position.line) return false
    const id = current.value!.id
    return run(() => stocktakingApi.resolve(id, position.line!, data), 'Klärung konnte nicht gespeichert werden.')
  }

  async function book() {
    const id = current.value!.id
    const done = await run(() => stocktakingApi.book(id), 'Inventur konnte nicht gebucht werden.')
    if (done) await loadCount(id, { quiet: true })
    return done
  }

  async function cancel() {
    const id = current.value!.id
    const done = await run(() => stocktakingApi.cancel(id), 'Inventur konnte nicht abgebrochen werden.')
    if (done) await loadCount(id, { quiet: true })
    return done
  }

  /** Delete a count that was never booked (administrators). */
  async function deleteCount(id: number) {
    saving.value = true
    error.value = null
    try {
      await stocktakingApi.remove(id)
      counts.value = counts.value.filter((count) => count.id !== id)
      if (current.value?.id === id) current.value = null
      return true
    } catch (e) {
      error.value = getApiErrorMessage(e, 'Inventur konnte nicht gelöscht werden.')
      return false
    } finally {
      saving.value = false
    }
  }

  async function lookup(code: string): Promise<LookupResult | null> {
    if (!current.value) return null
    try {
      return (await stocktakingApi.lookup(current.value.id, code)).data
    } catch (e) {
      error.value = getApiErrorMessage(e, 'Code konnte nicht aufgelöst werden.')
      return null
    }
  }

  async function loadLabels() {
    if (!current.value) return
    try {
      labels.value = (await stocktakingApi.locationLabels(current.value.id)).data.results
    } catch (e) {
      error.value = getApiErrorMessage(e, 'Etiketten konnten nicht geladen werden.')
    }
  }

  /**
   * Countable storage locations of a department: its own, central and shared ones,
   * never personal locations of members. The server decides again when starting.
   */
  async function loadLocations(departmentId: number | null) {
    try {
      const params = { is_member: false, limit: 500, ...(departmentId !== null ? { department: departmentId } : {}) }
      const rows = (await locationsApi.list(params)).data.results
      locations.value = rows.filter(row => !row.is_member && isCountableFor(row, departmentId))
    } catch (e) {
      error.value = getApiErrorMessage(e, 'Lagerorte konnten nicht geladen werden.')
    }
  }

  return {
    counts,
    locations,
    loadLocations,
    current,
    positions,
    articles,
    catalog,
    labels,
    loading,
    saving,
    error,
    offline,
    syncing,
    pendingSteps,
    countedFor,
    fetchCounts,
    createCount,
    loadCount,
    loadPositions,
    loadArticles,
    loadCatalog,
    searchCatalog,
    step,
    flush,
    completeArea,
    completeArticle,
    reopenArea,
    reopenArticle,
    assignArea,
    assignArticle,
    setReviewStatus,
    resolve,
    book,
    cancel,
    deleteCount,
    lookup,
    loadLabels,
  }
})
