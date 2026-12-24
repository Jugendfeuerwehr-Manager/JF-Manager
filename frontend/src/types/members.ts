/**
 * TypeScript types for the Members domain.
 * Canonical source — import from here, not from @/types/api.
 */

export type StatusCategory = 'applicant' | 'trial' | 'active' | 'passive' | 'left' | 'transferred'

export interface Status {
  id: number
  name: string
  color: string
  category: StatusCategory
  /** null: central stage, visible in every department */
  department: number | null
  sort_order: number
}

export interface Group {
  id: number
  name: string
  department?: number | null
  /** Read-only: a member may be in this group and further groups of its department (issue #76). */
  allows_multiple?: boolean
}

export interface Member {
  id: number
  name: string
  lastname: string
  full_name: string
  /** Missing without the right `view_member_birthday`; the age is always sent. */
  birthday?: string | null
  age: number
  email: string
  street: string
  zip_code: string
  city: string
  phone: string
  mobile: string
  notes: string
  joined: string | null
  left_at?: string | null
  /** Set once the member was anonymized (DSGVO); the row then holds no personal data. */
  anonymized_at?: string | null
  /** Only for holders of the health right; the text itself has its own endpoint. */
  has_health_notes?: boolean
  /** Detail only: the parent-notes right in one of the member's departments (issue #58). */
  can_manage_parent_notes?: boolean
  /** Date of the automatic anonymization after leaving (DSGVO), if any. */
  anonymize_due?: string | null
  /** Detail endpoint: how join and leave date count in the annual report. */
  movement?: import('@/types/membership').MemberMovement
  identityCardNumber: string
  canSwimm: boolean
  gender: 'male' | 'female' | 'diverse' | ''
  status: Status | null
  /** A member can be in several groups where the department allows it (issue #76). */
  groups: Group[]
  storage_location: number | null
  avatar: string | null
  avatar_url: string | null
  parents?: import('@/types/parents').Parent[]
  has_alert: boolean
  /** list endpoint */
  department_ids: number[]
  /** detail endpoint: the same ids under the model field's name */
  departments?: number[]
  /** Values of additional member fields, keyed by ``MemberFieldDefinition.key``. */
  extra_fields?: ExtraFieldValues
  /** List with `include=qualifications`; null: the caller may not see them for this member. */
  qualifications?: import('@/types/memberTable').MemberQualificationState[] | null
}

export type ExtraFieldValue = string | number | boolean
export type ExtraFieldValues = Record<string, ExtraFieldValue>
export type MemberFieldType = 'text' | 'textarea' | 'number' | 'date' | 'select' | 'checkbox'

/** An additional member field of the organisation (department null) or one department. */
export interface MemberFieldDefinition {
  id: number
  department: number | null
  key: string
  label: string
  field_type: MemberFieldType
  options: string[]
  help_text: string
  position: number
  active: boolean
  in_use: boolean
}

export type MemberFieldDefinitionInput = Pick<
  MemberFieldDefinition,
  'department' | 'label' | 'field_type' | 'options' | 'help_text'
> &
  Partial<Pick<MemberFieldDefinition, 'key' | 'position' | 'active'>>

export interface MemberCreate {
  name: string
  lastname: string
  birthday?: string | null
  email?: string
  street?: string
  zip_code?: string
  city?: string
  phone?: string
  mobile?: string
  notes?: string
  joined?: string | null
  left_at?: string | null
  identityCardNumber?: string
  canSwimm?: boolean
  gender?: 'male' | 'female' | 'diverse' | ''
  status?: number | null
  /** Replaces all groups; sent as a JSON list text in multipart so ``[]`` arrives too. */
  groups?: number[]
  storage_location?: number | null
  avatar?: File | null
}

// ─── Members list view contracts ────────────────────────────────────────────

export interface MemberLazyParams {
  first: number
  rows: number
  sortField: string
  sortOrder: 1 | -1
}

export interface MemberStatsBucket {
  label: string
  color?: string
  count?: number
}

export interface MemberStats {
  total: number
  gender: {
    male?: number
    female?: number
    diverse?: number
    unknown?: number
  }
  age?: {
    avg?: number | null
    min?: number
    max?: number
    buckets?: MemberStatsBucket[]
  } | null
  by_status: { name: string; count: number; color: string }[]
  can_swim: number
  by_group: { name: string; count: number }[]
}
