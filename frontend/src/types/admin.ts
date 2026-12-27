import type { PaginatedResponse } from '@/types/api'

export interface Permission {
  id: number
  name: string
  codename: string
  app_label: string
  model: string
  full_codename: string
  description: string
}

export interface AuthGroup {
  id: number
  name: string
  user_count: number
  permissions_count: number
}

export interface AuthGroupDetail {
  id: number
  name: string
  permissions: Permission[]
  users: number[]
}

export interface AuthGroupWrite {
  name: string
  permission_ids: number[]
}

/** One role of a person and where it applies (null: the whole organisation). */
export interface AdminUserRole {
  template_id: number | null
  name: string
  department_id: number | null
  department: string
}

export interface AdminUser {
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
  /** Portal accounts (parents, members) use the portal only and take no roles. */
  account_kind?: 'staff' | 'portal'
  email_signature: string
  theme_mode: string
  auth_source: 'local' | 'ldap' | 'oidc'
  date_joined: string
  last_login: string | null
  groups: AuthGroup[]
  /** Authenticator app or passkey set up (list view). */
  mfa_enabled?: boolean
  /** List view only; null when the account may not see role assignments. */
  roles?: AdminUserRole[] | null
}

export interface AdminUserMfa {
  enabled: boolean
  totp: boolean
  passkeys: number
  /** False for the own account and for administrative accounts (console only). */
  ui_reset_allowed: boolean
  reset_blocker: 'self' | 'console_only' | null
}

/** What removing an account would do (superuser only, #46). */
export interface AccountRemovalPlan {
  mode: 'delete' | 'anonymize'
  blocker: 'self' | 'portal_link' | null
  detail: string | null
  references: { label: string; count: number }[]
}

export interface AdminUserDetail extends AdminUser {
  permissions: string[]
  mfa?: AdminUserMfa
}

export interface AdminUserWrite {
  username: string
  email: string
  first_name: string
  last_name: string
  phone?: string
  mobile_phone?: string
  street?: string
  zip_code?: string
  city?: string
  is_staff: boolean
  is_active: boolean
  is_superuser: boolean
  email_signature?: string
  theme_mode?: string
  password?: string
  group_ids?: number[]
}

export type PaginatedAdminUsers = PaginatedResponse<AdminUser>
export type PaginatedAuthGroups = PaginatedResponse<AuthGroup>
export type PaginatedPermissions = PaginatedResponse<Permission>

// Permission categories for the UI
export interface PermissionCategory {
  label: string
  icon: string
  permissions: Permission[]
}
