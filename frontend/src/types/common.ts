/**
 * Shared/common TypeScript types used across multiple domains.
 *
 * Includes: auth types, pagination wrapper, user profile, app settings.
 */
import type { UserDepartmentRoleMini } from './departments'

// ── Pagination ──────────────────────────────────────────────────────────────

export interface PaginatedResponse<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

// ── Auth ─────────────────────────────────────────────────────────────────────

export interface LoginRequest {
  username: string
  password: string
}

// ── User profile ─────────────────────────────────────────────────────────────

export interface UserGroup {
  id: number
  name: string
}

export type InstallDevice = 'ios' | 'android' | 'desktop'

export interface UserInfo {
  qualified_permissions?: string[]
  id: number
  username: string
  email: string
  first_name: string
  last_name: string
  full_name: string
  phone: string
  mobile_phone: string
  street: string
  zip_code: string
  city: string
  is_staff: boolean
  is_active: boolean
  is_superuser: boolean
  date_joined: string
  last_login: string | null
  avatar: string | null
  avatar_url: string | null
  email_signature?: string
  theme_mode?: 'light' | 'dark' | 'system'
  /** Device types whose one-time install guide was shown or that run the installed app. */
  install_guide_seen?: InstallDevice[]
  /** Address of the module in the middle of the bottom bar on phones; empty = suggestion. */
  quick_module?: string
  auth_source: 'local' | 'ldap' | 'oidc'
  /** Portal accounts (parents, members) only reach the portal area. */
  account_kind?: 'staff' | 'portal'
  groups: UserGroup[]
  permissions: string[]
  department_roles: UserDepartmentRoleMini[]
  has_org_wide_access: boolean
  favorite_department: number | null
}

// ── App settings ─────────────────────────────────────────────────────────────

export interface AppSettings {
  app_name: string
  organization_name: string
  contact_email: string
  equipment_manager_email: string
  service_start_time: string  // "HH:mm"
  service_end_time: string    // "HH:mm"
}
