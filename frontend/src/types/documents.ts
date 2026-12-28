/** Word and PowerPoint templates for certificates and form letters (issue #71). */

/** member: certificates and letters; operation: confirmation created inside an operation */
export type DocumentTemplateKind = 'member' | 'operation'

export interface DocumentTemplate {
  id: number
  name: string
  description: string
  kind: DocumentTemplateKind
  /** null: template of the whole organisation */
  department: number | null
  original_filename: string
  is_active: boolean
  updated_at: string
  can_change: boolean
  can_delete: boolean
}

export interface DocumentTemplateInput {
  name: string
  description: string
  kind: DocumentTemplateKind
  department: number | null
  is_active: boolean
  /** Missing when only the details change. */
  file?: File | null
}

export interface DocumentPlaceholder {
  key: string
  label: string
}

export interface DocumentPlaceholderList extends DocumentPlaceholder {
  /** Suggested name of a row, e.g. `m` in `{% for m in material %}` */
  item: string
  fields: DocumentPlaceholder[]
}

export interface DocumentPlaceholders {
  fields: DocumentPlaceholder[]
  /** Only with the operations module */
  operation_fields: DocumentPlaceholder[]
  extra_fields: DocumentPlaceholder[]
  lists: DocumentPlaceholderList[]
}

export type DocumentSampleKind = 'letter' | 'certificate' | 'slides' | 'demo' | 'confirmation'
