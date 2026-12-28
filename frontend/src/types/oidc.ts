/**
 * OIDC / SSO Types
 * TypeScript interfaces for OpenID Connect authentication
 */

// ============================================================================
// Public config (shown on login page — no secrets)
// ============================================================================

export interface OIDCPublicConfig {
  enabled: boolean
  provider_name: string
  hide_local_login: boolean
}

// ============================================================================
// Login flow
// ============================================================================

export interface OIDCLoginResponse {
  authorization_url: string
}

// ============================================================================
// Settings (admin UI)
// ============================================================================

export type MfaMode = 'local' | 'provider_amr' | 'provider_acr'

export interface OIDCAcrMapping {
  acr_value: string
  level: 'aal1' | 'aal2'
}

export interface OIDCSettings {
  enabled: boolean
  provider_name: string
  issuer_url: string
  client_id: string
  client_secret?: string  // write-only
  has_client_secret: boolean
  callback_url?: string  // read-only, computed by backend from request
  backchannel_logout_url?: string  // read-only, computed by backend from request
  scope: string
  groups_claim: string
  staff_group: string
  admin_group: string
  require_group_mapping: boolean
  hide_local_login: boolean
  mfa_mode: MfaMode
  step_up_acr: string
  acr_mappings: OIDCAcrMapping[]
  mfa_delegation_allowed: boolean  // read-only, set on the host
}

// ============================================================================
// Group mappings
// ============================================================================

export interface OIDCGroupMapping {
  id: number
  group_claim_value: string
  department: number | null
  department_name: string
  auth_groups: { id: number; name: string; role_name: string | null }[]
  auth_group_ids: number[]
  revoke_on_mismatch: boolean
  privileged: boolean
}

export interface OIDCGroupMappingCreate {
  group_claim_value: string
  department?: number | null
  auth_group_ids?: number[]
  revoke_on_mismatch?: boolean
}

// ============================================================================
// Discovery test result
// ============================================================================

export interface OIDCDiscoveryResult {
  ok: boolean
  detail?: string
  issuer?: string
  authorization_endpoint?: string
  token_endpoint?: string
  userinfo_endpoint?: string
  jwks_uri?: string
  scopes_supported?: string[]
  claims_supported?: string[]
  acr_values_supported?: string[]
  checks?: ProviderCheck[]
}

export type ProviderCheckId = 'issuer' | 'endpoints' | 'signature' | 'pkce' | 'logout' | 'levels' | 'par'

export interface ProviderCheck {
  id: ProviderCheckId
  status: 'ok' | 'error' | 'warning' | 'optional'
}

// ============================================================================
// Setup assistant: trial login (no account, no session, no roles)
// ============================================================================

/** Second factor settings to test before they are saved. */
export type FactorSettings = Pick<OIDCSettings, 'mfa_mode' | 'step_up_acr' | 'acr_mappings'>

export interface TrialFactorResult {
  accepted: boolean
  problem: '' | 'no_auth_time' | 'no_second_factor' | 'not_fresh' | 'same_authentication'
  confirmations: number
  required: number
}

export interface TrialSuccess {
  ok: true
  claims: string[]
  values: { email_verified?: unknown; acr?: unknown; amr?: unknown; auth_time?: unknown }
  groups_claim: string
  groups_sent: boolean
  groups: string[]
  unmapped_groups: string[]
  account: 'new' | 'existing' | 'rejected'
  account_problem: '' | 'no_mapping' | 'no_email' | 'email_unverified' | 'email_taken' | 'inactive'
  account_problem_text: string
  roles: { group: string; department: string | null; roles: string[] }[]
  superuser: boolean
  staff: boolean
  privileged: boolean
  second_factor_required: boolean
  factor?: TrialFactorResult
}

export interface TrialFailure {
  ok: false
  error: string
  provider_error?: string
}

export type TrialReport = TrialSuccess | TrialFailure
export type TrialReportResponse = { status: 'pending' } | { status: 'done'; report: TrialReport }

export interface OIDCSetupStatus {
  emergency_admin: boolean
  superuser_from_claim: boolean
}
