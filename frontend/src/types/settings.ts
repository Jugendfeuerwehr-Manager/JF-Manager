/**
 * Settings Types
 * TypeScript interfaces for application settings management
 */

// ============================================================================
// Settings Interfaces
// ============================================================================

export interface GeneralSettings {
  title: string
  slug: string
  logo_url: string
  /** Base colour as #rrggbb; accessible shades are derived in the browser. */
  brand_color?: string
}

export interface LoginTexts {
  eyebrow: string
  headline: string
  intro: string
  footer: string
  help: string
}

export interface PublicBranding {
  title: string
  slug: string
  logo_url: string
  brand_color?: string
  /** Plain texts of the login page (CFG-02); empty hides the element. */
  login_texts?: LoginTexts
  /** Which legal texts are published (DSGVO). */
  legal?: { imprint: boolean, privacy: boolean, portal_terms?: boolean }
}

export interface EmailSettings {
  email_host: string
  email_port: number
  email_use_tls: boolean
  email_use_ssl: boolean
  email_host_user: string
  email_host_password?: string  // Write-only field
  has_email_host_password?: boolean
  email_credentials_unavailable?: boolean
  default_from_email: string
}

export interface MemberSettings {
  alert_threshold: number
  alert_threshold_last_entries: number
}

export interface ServiceSettings {
  service_start_time: string  // Format: "HH:MM"
  service_end_time: string    // Format: "HH:MM"
  push_show_title: boolean
  /** Staff may subscribe to their services with a secret address (CAL-01). */
  calendar_feed: boolean
  /** Vehicle reports may list members of every fire brigade department. */
  cross_department_crew: boolean
  /** Minutes after the end of an operation until somebody can work again. */
  confirmation_extra_minutes: number
  /** People with an account are told 90 and 30 days before a record expires. */
  qualification_reminders: boolean
}

export interface OrderSettings {
  equipment_manager_email: string
}

export interface LdapSettings {
  enabled: boolean
  server_uri: string
  start_tls: boolean
  ca_cert_file: string
  ca_cert_content: string
  disable_cert_validation: boolean
  bind_dn: string
  bind_password?: string
  has_bind_password: boolean
  user_search_base_dn: string
  user_search_filter: string
  group_search_base_dn: string
  group_search_filter: string
  group_type: 'group_of_names' | 'active_directory'
  mirror_groups: boolean
  require_group: string
}

export interface AllSettings {
  general?: GeneralSettings
  email?: EmailSettings
  member?: MemberSettings
  service?: ServiceSettings
  order?: OrderSettings
  ldap?: LdapSettings
  oidc?: OidcSettingsSummary
}

/** Subset of OIDCSettings used in AllSettings (mirrors backend OIDCSettingsSerializer) */
export interface OidcSettingsSummary {
  enabled: boolean
  provider_name: string
  issuer_url: string
  client_id: string
  has_client_secret: boolean
  scope: string
  groups_claim: string
  staff_group: string
  admin_group: string
  require_group_mapping: boolean
  hide_local_login: boolean
}

// ============================================================================
// LDAP Department Role Mapping Types
// ============================================================================

export interface AuthGroupMini {
  id: number
  name: string
}

export interface LdapDepartmentRoleMapping {
  id: number
  ldap_group_dn: string
  department: number
  department_name: string
  auth_groups: AuthGroupMini[]
  auth_group_ids: number[]
  revoke_on_mismatch: boolean
}

export interface LdapDepartmentRoleMappingCreate {
  ldap_group_dn: string
  department: number
  auth_group_ids?: number[]
  revoke_on_mismatch?: boolean
}

export interface LdapBrowseRequest {
  base_dn: string
  filter?: string
  scope?: 'one' | 'subtree'
  attributes?: string[]
}

export interface LdapBrowseEntry {
  dn: string
  cn?: string | string[]
  ou?: string | string[]
  description?: string | string[]
  objectClass?: string | string[]
  [key: string]: string | string[] | undefined
}

export interface LdapBrowseResult {
  ok: boolean
  entries: LdapBrowseEntry[]
  total: number
  detail?: string
}

// ============================================================================
// Permissions Interfaces
// ============================================================================

export interface CategoryPermissions {
  can_view: boolean
  can_change: boolean
}

export interface SettingsPermissions {
  can_view_all: boolean
  can_change_all: boolean
  categories: {
    general: CategoryPermissions
    email: CategoryPermissions
    member: CategoryPermissions
    service: CategoryPermissions
    order: CategoryPermissions
    ldap: CategoryPermissions
    oidc: CategoryPermissions
    [key: string]: CategoryPermissions
  }
}

// ============================================================================
// API Request/Response Types
// ============================================================================

export type SettingsCategory = 'general' | 'email' | 'email-templates' | 'member' | 'service' | 'order' | 'ldap' | 'oidc' | 'training' | 'vocabulary' | 'modules' | 'login' | 'security' | 'push' | 'setup' | 'catalog' | 'operations' | 'privacy'

export interface CategorySettingsUpdate {
  category: SettingsCategory
  settings: Record<string, unknown>
}

// ============================================================================
// Tab Configuration
// ============================================================================

/** People, roles and departments are settings pages without a settings category of their own. */
export type SettingsPageId = SettingsCategory | 'people' | 'roles' | 'departments' | 'log'

export interface SettingsTab {
  id: SettingsPageId
  title: string
  icon: string
  description: string
}

/** One entry of the settings navigation; several pages of a topic appear as tabs. */
export interface SettingsTopic {
  key: string
  title: string
  icon: string
  description: string
  to: string
  pages: SettingsTab[]
}

export interface SettingsNavGroup {
  label: string
  topics: SettingsTopic[]
}

// ============================================================================
// Store State
// ============================================================================

export interface SettingsState {
  general: GeneralSettings | null
  email: EmailSettings | null
  member: MemberSettings | null
  service: ServiceSettings | null
  order: OrderSettings | null
  ldap: LdapSettings | null
  permissions: SettingsPermissions | null
  loading: boolean
  error: string | null
}
