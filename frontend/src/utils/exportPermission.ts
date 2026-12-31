import type { UserInfo } from '@/types/api'

/** Whether a right such as 'membership.view_annualreport' holds in one department, whichever is selected. */
export function hasPermInDepartment(user: UserInfo | null, permission: string, department: number): boolean {
  if (!user) return false
  if (user.is_superuser || user.qualified_permissions?.includes(permission)) return true
  return user.department_roles.some(role => role.department_id === department && role.qualified_permissions?.includes(permission))
}

export function canExport(user: UserInfo | null, codename: string, department: number | null): boolean {
  if (!user) return false
  if (user.is_superuser) return true
  const contains = (permissions: string[]) => permissions.includes(codename) || permissions.includes(`members.${codename}`)
  if (contains(user.permissions)) return true
  return user.department_roles.some(role => (department === null || role.department_id === department) && contains(role.permissions))
}
