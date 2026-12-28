import axios, { type AxiosError, type InternalAxiosRequestConfig } from 'axios'
import { clearResponseCache } from '@/utils/responseCache'

/**
 * Browser sessions use an HttpOnly cookie set by the backend; the SPA never
 * sees an access token. Frontend and API must share one origin so the CSRF
 * cookie can be returned as header (axios does this for same-origin requests).
 */
const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api/v1',
  headers: {
    'Content-Type': 'application/json'
  },
  withCredentials: true,
  xsrfCookieName: 'csrftoken',
  xsrfHeaderName: 'X-CSRFToken',
})

export type SessionProblem = 'expired' | 'mfa_setup_required'
type SessionProblemListener = (problem: SessionProblem) => void
const sessionListeners = new Set<SessionProblemListener>()

/** The auth store subscribes here; avoids an import cycle with Pinia. */
export function onSessionProblem(listener: SessionProblemListener): () => void {
  sessionListeners.add(listener)
  return () => sessionListeners.delete(listener)
}

/** Why the dialog opens: a sensitive action, or the second factor has to be repeated. */
export type StepUpReason = 'action' | 'reverification'
type StepUpHandler = (reason: StepUpReason) => Promise<boolean>
const STEP_UP_REASONS: Record<string, StepUpReason> = {
  reauthentication_required: 'action',
  mfa_reverification_required: 'reverification',
}
let stepUpHandler: StepUpHandler | null = null
let pendingStepUp: Promise<boolean> | null = null

/**
 * Registered by the global confirmation dialog. Actions that widen access answer
 * 403 `reauthentication_required`, sessions whose second factor is too old
 * `mfa_reverification_required`; after a successful confirmation the request is
 * sent once more.
 */
export function setStepUpHandler(handler: StepUpHandler | null): void {
  stepUpHandler = handler
}

function blobText(blob: Blob): Promise<string> {
  if (typeof blob.text === 'function') return blob.text()
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result))
    reader.onerror = () => reject(reader.error)
    reader.readAsText(blob)
  })
}

async function errorCode(data: unknown): Promise<string | undefined> {
  // Download requests receive their error body as Blob.
  if (typeof Blob !== 'undefined' && data instanceof Blob) {
    try {
      return (JSON.parse(await blobText(data)) as { code?: string }).code
    } catch {
      return undefined
    }
  }
  return (data as { code?: string } | undefined)?.code
}

const READING = new Set(['get', 'head', 'options'])
/** Sent as POST because of their size, but nothing is saved. */
const READING_POSTS = new Set(['/emails/recipient_check/'])

/** Kept list answers are outdated once something is saved, even if the server refuses it (conflict). */
function forgetAnswersAfterWrite(config: InternalAxiosRequestConfig | undefined) {
  if (!config || READING.has(config.method?.toLowerCase() ?? 'get')) return
  if (READING_POSTS.has(config.url ?? '')) return
  clearResponseCache()
}

// Request interceptor - add the active department filter.
//
// The active department is intentionally attached to most GET requests so the
// backend can resolve department-scoped permissions and default context.
// Endpoints that expose central/shared records must therefore treat this query
// parameter as an active-context hint, not as a hard exclusion of department=NULL.
apiClient.interceptors.request.use(
  (config: InternalAxiosRequestConfig) => {
    forgetAnswersAfterWrite(config)
    // Inject active department as query param for scoped list endpoints.
    // Only inject on GET requests to avoid interfering with write operations.
    // Skip the /departments/ endpoint itself and /admin/ routes.
    const activeDeptId = localStorage.getItem('activeDepartmentId')
    if (
      activeDeptId &&
      config.method?.toLowerCase() === 'get' &&
      config.url &&
      !config.url.startsWith('/departments') &&
      !config.url.startsWith('/admin/') &&
      !config.url.startsWith('/auth/')
    ) {
      if (config.params instanceof URLSearchParams) {
        // Spreading URLSearchParams would drop every filter (repeated keys such as type=a&type=b included).
        const params = new URLSearchParams(config.params)
        if (!params.has('department')) params.set('department', activeDeptId)
        config.params = params
      } else {
        config.params = {
          ...config.params,
          // An explicit department is a deliberate target/filter from the caller.
          ...(config.params?.department == null ? { department: activeDeptId } : {}),
        }
      }
    }

    return config
  },
  (error: AxiosError) => Promise.reject(error)
)

apiClient.interceptors.response.use(
  (response) => {
    forgetAnswersAfterWrite(response.config)
    return response
  },
  async (error: AxiosError) => {
    forgetAnswersAfterWrite(error.config)
    const status = error.response?.status
    const config = error.config as (InternalAxiosRequestConfig & { _stepUpRetried?: boolean }) | undefined
    const url = config?.url ?? ''
    // Login, MFA and status calls report their own outcome to the caller.
    if (status === 401 && !url.startsWith('/auth/session')) {
      sessionListeners.forEach(listener => listener('expired'))
    } else if (status === 403) {
      const code = await errorCode(error.response?.data)
      if (code === 'mfa_setup_required') {
        sessionListeners.forEach(listener => listener('mfa_setup_required'))
        return Promise.reject(error)
      }
      const reason = code ? STEP_UP_REASONS[code] : undefined
      if (reason && stepUpHandler && config && !config._stepUpRetried) {
        // Parallel requests share one confirmation dialog.
        pendingStepUp ??= stepUpHandler(reason).finally(() => { pendingStepUp = null })
        if (await pendingStepUp) {
          config._stepUpRetried = true
          return apiClient(config)
        }
      }
    }
    return Promise.reject(error)
  }
)

export default apiClient
