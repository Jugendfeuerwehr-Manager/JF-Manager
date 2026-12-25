/**
 * OIDC API client
 * All calls to the OIDC authentication endpoints. The login flow is bound to
 * the browser session cookie, so it uses the shared same-origin client.
 */
import apiClient from './index'
import type {
  FactorSettings,
  OIDCDiscoveryResult,
  OIDCGroupMapping,
  OIDCGroupMappingCreate,
  OIDCLoginResponse,
  OIDCPublicConfig,
  OIDCSettings,
  OIDCSetupStatus,
  TrialReportResponse,
} from '@/types/oidc'

export const oidcApi = {
  /**
   * Fetch the public OIDC config (enabled, provider_name, hide_local_login).
   * Called on the login page without auth.
   */
  getPublicConfig() {
    return apiClient.get<OIDCPublicConfig>('/auth/oidc/public-config/')
  },

  /**
   * Get the authorization URL to redirect the user to the IdP.
   * State, nonce and PKCE verifier are stored in this browser's session.
   * With `confirm` the signed-in person has to authenticate again there;
   * with `popup` that ends on the page which closes its own window.
   */
  getLoginUrl(next?: string, confirm = false, popup = false) {
    const params = {
      ...(next ? { next } : {}),
      ...(confirm ? { confirm: '1' } : {}),
      ...(popup ? { popup: '1' } : {}),
    }
    return apiClient.get<OIDCLoginResponse>('/auth/oidc/login/', { params })
  },

  // -------------------------------------------------------------------------
  // Settings API (requires auth + change_oidc_settings permission)
  // -------------------------------------------------------------------------

  getSettings() {
    return apiClient.get<OIDCSettings>('/settings/oidc/')
  },

  updateSettings(data: Partial<OIDCSettings>) {
    return apiClient.patch<OIDCSettings>('/settings/oidc/', data)
  },

  testDiscovery(issuerUrl: string) {
    return apiClient.post<OIDCDiscoveryResult>('/settings/oidc/test-discovery/', {
      issuer_url: issuerUrl,
    })
  },

  // -------------------------------------------------------------------------
  // Setup assistant
  // -------------------------------------------------------------------------

  /** Trial login with the stored connection; with `factor` it also tests these settings. */
  startTrial(factor?: FactorSettings) {
    return apiClient.post<OIDCLoginResponse>('/auth/oidc/test-login/start/', factor ?? {})
  },

  /** The report of the last trial login; the server deletes it on reading. */
  takeTrialReport() {
    return apiClient.post<TrialReportResponse>('/auth/oidc/test-login/report/')
  },

  setupStatus() {
    return apiClient.get<OIDCSetupStatus>('/auth/oidc/setup-status/')
  },

  // -------------------------------------------------------------------------
  // Group mappings
  // -------------------------------------------------------------------------

  listGroupMappings() {
    return apiClient.get<OIDCGroupMapping[]>('/oidc-group-mappings/')
  },

  createGroupMapping(data: OIDCGroupMappingCreate) {
    return apiClient.post<OIDCGroupMapping>('/oidc-group-mappings/', data)
  },

  deleteGroupMapping(id: number) {
    return apiClient.delete(`/oidc-group-mappings/${id}/`)
  },
}
