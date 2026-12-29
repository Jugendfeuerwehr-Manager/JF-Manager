/** Word and PowerPoint templates for certificates and form letters (issue #71). */

/** A field only the template knows; its content is entered when a document is created. */
export interface DocumentCustomField {
  key: string
  /** Known placeholder that may have been meant, or empty. */
  similar: string
}

export interface DocumentTemplate {
  id: number
  name: string
  description: string
  /** null: template of the whole organisation */
  department: number | null
  original_filename: string
  custom_fields: DocumentCustomField[]
  is_active: boolean
  updated_at: string
  can_change: boolean
  can_delete: boolean
}

export interface DocumentTemplateInput {
  name: string
  description: string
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
  extra_fields: DocumentPlaceholder[]
  lists: DocumentPlaceholderList[]
}

/** What was entered for the own fields; `member_values` win over `shared_values`. */
export interface DocumentEntries {
  shared_values: Record<string, string>
  member_values: Record<number, Record<string, string>>
}

/** A member a document is created for. */
export interface DocumentRecipient {
  id: number
  name: string
  lastname: string
}

/** The same content for everyone, or one per member (by member id). */
export interface CustomFieldEntry {
  mode: 'shared' | 'individual'
  shared: string
  individual: Record<number, string>
}

export type DocumentSampleKind = 'letter' | 'certificate' | 'slides' | 'demo'
