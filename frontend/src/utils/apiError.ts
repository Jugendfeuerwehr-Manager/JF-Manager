/**
 * Utility for extracting human-readable error messages from API errors.
 *
 * Usage in catch blocks:
 *   } catch (err) {
 *     someError.value = getApiErrorMessage(err, 'Fallback message')
 *   }
 */

type ApiErrorShape = {
  response?: {
    status?: number
    data?: unknown
  }
  message?: string
  code?: string
}

function readableText(value: unknown): string | null {
  if (typeof value !== 'string') return null
  return value.trim() ? value : null
}

/** First message of a DRF field error: a string, a list of strings or a list of `{path, message}`. */
function fieldMessage(value: unknown): string | null {
  const text = readableText(value)
  if (text) return text
  if (!Array.isArray(value) || !value.length) return null
  const first: unknown = value[0]
  if (first && typeof first === 'object' && 'message' in first) return readableText(first.message)
  return readableText(first)
}

export function getApiErrorMessage(error: unknown, fallback: string): string {
  const e = error as ApiErrorShape
  const response = e.response
  if (!response) {
    // The browser only says "Network Error" or "timeout of … exceeded".
    if (e.code === 'ERR_NETWORK' || e.code === 'ECONNABORTED' || e.message === 'Network Error') {
      return `${fallback.replace(/[.!]$/, '')}: keine Verbindung zum Server.`
    }
    // Programming errors carry technical English texts.
    if (error instanceof TypeError || error instanceof RangeError || error instanceof ReferenceError) return fallback
    return readableText(e.message) ?? fallback
  }
  const data = response.data
  // HTML error pages (Django's 500 page, proxy errors) carry no message for people.
  if (!data || typeof data !== 'object' || Array.isArray(data)) {
    return response.status ? `${fallback} (HTTP ${response.status})` : fallback
  }
  const record = data as Record<string, unknown>
  const detail = readableText(record.detail)
  if (detail) return detail
  for (const value of Object.values(record)) {
    const message = fieldMessage(value)
    if (message) return message
  }
  return fallback
}

export type ApiErrorKind = 'forbidden' | 'unauthorized' | 'not_found' | 'conflict' | 'validation' | 'network' | 'server'

/**
 * Sorts an API error into the states the UI distinguishes, so a missing
 * permission or a lost connection is never shown as "no data".
 */
export function classifyApiError(error: unknown): ApiErrorKind {
  const e = error as { response?: { status?: number }; code?: string }
  const status = e.response?.status
  if (status === undefined) return 'network'
  if (status === 401) return 'unauthorized'
  if (status === 403) return 'forbidden'
  if (status === 404) return 'not_found'
  if (status === 409 || status === 412) return 'conflict'
  if (status >= 400 && status < 500) return 'validation'
  return 'server'
}

/** Download requests receive their error body as Blob; returns the error with the parsed body. */
export async function readBlobError(error: unknown): Promise<unknown> {
  const response = (error as ApiErrorShape).response
  if (!(response?.data instanceof Blob)) return error
  try {
    return { response: { status: response.status, data: JSON.parse(await response.data.text()) as unknown } }
  } catch {
    return { response: { status: response.status } }
  }
}
