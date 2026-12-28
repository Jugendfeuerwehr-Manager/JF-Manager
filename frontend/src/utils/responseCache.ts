/**
 * Answers of list requests, kept in memory so a page that was already open appears at once.
 *
 * The page shows the kept answer and asks the server again in the background; only a different
 * answer changes what is on screen. Nothing is written to the device: a reload or logout (which
 * reloads) forgets everything. Every write request empties the cache, so an own change never
 * brings back older data.
 *
 * For lists and overviews only. Forms keep loading fresh data, because a late answer would
 * replace what somebody is typing.
 */
import { getCurrentScope, onScopeDispose, type Ref } from 'vue'
import { savesData, whenIdle } from '@/utils/idle'
import { classifyApiError, getApiErrorMessage } from '@/utils/apiError'

/** Older answers are not shown any more; the page then loads as on the first visit. */
export const MAX_AGE_MS = 15 * 60_000
const MAX_ENTRIES = 80

interface Entry { text: string; at: number }
interface Answer { data: unknown; text: string | undefined }

const entries = new Map<string, Entry>()
/** Running requests; a second caller with the same question waits for the same answer. */
const running = new Map<string, Promise<Answer>>()
/** Counts writes. An answer that was requested before a write may already be outdated. */
let writes = 0

export function clearResponseCache() {
  writes++
  entries.clear()
  running.clear()
}

/** Key order and empty parameters make no difference to the request. */
function keyOf(name: string, params: unknown): string {
  const plain = params && typeof params === 'object' && !Array.isArray(params)
    ? Object.entries(params).filter(([, value]) => value !== undefined).sort(([a], [b]) => a.localeCompare(b))
    : params
  // The API client adds the active department to every request.
  return JSON.stringify([name, localStorage.getItem('activeDepartmentId'), plain ?? null])
}

function keptText(key: string): string | undefined {
  const entry = entries.get(key)
  if (!entry) return undefined
  if (Date.now() - entry.at <= MAX_AGE_MS) return entry.text
  entries.delete(key)
  return undefined
}

function keep(key: string, text: string) {
  entries.delete(key)
  entries.set(key, { text, at: Date.now() })
  const oldest = entries.keys().next().value
  if (entries.size > MAX_ENTRIES && oldest !== undefined) entries.delete(oldest)
}

async function ask(key: string, request: () => Promise<{ data: unknown }>): Promise<Answer> {
  const startedAt = writes
  try {
    const { data } = await request()
    // Kept as text: stores change their rows in place, the kept answer must stay as it was.
    const text = JSON.stringify(data) as string | undefined
    if (startedAt === writes && text !== undefined) keep(key, text)
    return { data, text }
  } catch (error) {
    if (startedAt === writes) entries.delete(key)
    throw error
  } finally {
    if (startedAt === writes) running.delete(key)
  }
}

async function askOnce(key: string, request: () => Promise<{ data: unknown }>): Promise<Answer> {
  const present = running.get(key)
  if (present) {
    const { data, text } = await present
    return { data: text === undefined ? data : JSON.parse(text), text }
  }
  const answer = ask(key, request)
  running.set(key, answer)
  return answer
}

interface LoaderOptions<P, T> {
  /** Unique name; part of the key. */
  name: string
  request: (params: P) => Promise<{ data: T }>
  /** Takes the answer over into the store. Called again when the background answer differs. */
  apply: (data: T, params: P) => void
  /** True only while there is nothing to show yet. */
  loading?: Ref<boolean>
  error?: Ref<string | null>
  /** Fallback text for `error`. */
  message?: string
  /** The background request was refused although the kept answer is on screen. */
  refreshFailed?: (error: unknown) => void
  /** What identifies the request when the parameters contain the current time. */
  key?: (params: P) => unknown
  /** The request that probably follows (next page, next month); asked ahead once this one is shown. */
  next?: (data: T, params: P) => P | undefined
}

/** `next` for lists with offset and limit. */
export function nextPage<P extends { offset?: number; limit?: number }>(data: { count: number }, params: P | undefined): P | undefined {
  if (!params?.limit) return undefined
  const offset = (params.offset ?? 0) + params.limit
  return offset < data.count ? { ...params, offset } : undefined
}

/**
 * Loader for one piece of store state. Resolves as soon as there is something to show: right
 * away with a kept answer, otherwise after the request. Only the latest call may change the state.
 */
export function cachedLoader<T, P = void>(options: LoaderOptions<P, T>) {
  let latest = 0
  // Created in a component: a late answer must not act on a page that is already closed.
  if (getCurrentScope()) onScopeDispose(() => { latest++ })
  const keyFor = (params: P) => keyOf(options.name, options.key ? options.key(params) : params)

  async function refresh(key: string, shown: string, call: number, params: P) {
    try {
      let startedAt: number
      let answer: Answer
      do {
        startedAt = writes
        answer = await askOnce(key, () => options.request(params))
        // Something was saved meanwhile: this answer may lack it, so ask again.
      } while (startedAt !== writes && call === latest)
      if (call === latest && answer.text !== shown) options.apply(answer.data as T, params)
    } catch (error) {
      // Without a connection the shown data stays; a lost right or deleted record is reported.
      if (call !== latest || classifyApiError(error) === 'network') return
      if (options.error) options.error.value = getApiErrorMessage(error, options.message ?? 'Laden fehlgeschlagen')
      options.refreshFailed?.(error)
    }
  }

  /** Asks ahead of time; the answer waits in the cache and no state changes. */
  async function prefetch(params: P): Promise<void> {
    const key = keyFor(params)
    if (keptText(key) !== undefined) return
    await askOnce(key, () => options.request(params)).catch(() => { /* the page asks again and reports it */ })
  }

  function askNext(data: T, params: P, call: number) {
    const following = options.next?.(data, params)
    if (following === undefined || savesData()) return
    // Paging on quickly: only what follows the page on screen is worth asking for.
    whenIdle(() => { if (call === latest) void prefetch(following) })
  }

  async function load(params: P): Promise<void> {
    const call = ++latest
    if (options.error) options.error.value = null
    const key = keyFor(params)
    const shown = keptText(key)

    if (shown !== undefined) {
      if (options.loading) options.loading.value = false
      const data = JSON.parse(shown) as T
      options.apply(data, params)
      askNext(data, params, call)
      void refresh(key, shown, call, params)
      return
    }

    if (options.loading) options.loading.value = true
    try {
      const { data } = await askOnce(key, () => options.request(params))
      if (call === latest) {
        options.apply(data as T, params)
        askNext(data as T, params, call)
      }
    } catch (error) {
      if (call !== latest) return
      if (options.error) options.error.value = getApiErrorMessage(error, options.message ?? 'Laden fehlgeschlagen')
      throw error
    } finally {
      if (call === latest && options.loading) options.loading.value = false
    }
  }

  /** The kept answer without asking the server; undefined if there is none (any more). */
  function kept(params: P): T | undefined {
    const text = keptText(keyFor(params))
    return text === undefined ? undefined : JSON.parse(text) as T
  }

  return Object.assign(load, { prefetch, kept })
}
