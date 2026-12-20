/** Group policy per department (issue #76): may a member belong to several groups? */

export interface GroupPolicyOrganization {
  value: boolean
  effective: boolean
  editable: boolean
  version: number
  /** Members that keep "one group" from being saved; 0 while one group applies. */
  members_in_several_groups: number
}

export interface GroupPolicyDepartment {
  id: number
  name: string
  code: string
  color: string
  /** null: no row of its own, the organisation default applies. */
  value: boolean | null
  effective: boolean
  editable: boolean
  version: number
  members_in_several_groups: number
}

export interface GroupPolicyOverview {
  organization: GroupPolicyOrganization
  departments: GroupPolicyDepartment[]
}

/** 'org' or a department id. */
export type GroupPolicyTarget = 'org' | number

export interface GroupPolicyWrite {
  allow_multiple_groups: boolean | null
  version: number
}

export interface GroupPolicyConflictMember {
  id: number
  full_name: string
  groups: string[]
}

/** 409 body when "one group" would break existing memberships. */
export interface GroupPolicyConflict {
  code: 'multiple_groups_in_use'
  detail: string
  count: number
  members: GroupPolicyConflictMember[]
  hidden_count: number
}
