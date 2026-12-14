/**
 * TypeScript types for Member Events and Event Types.
 * Canonical source — import from here, not from @/types/api.
 */

export interface EventType {
  id: number
  name: string
  department: number | null
  /** Default for new entries of this type: shown in the parent portal (issue #58). */
  parent_visible?: boolean
  event_count?: number
}

export interface EventTypeCreate {
  name: string
  department?: number | null
  parent_visible?: boolean
}

export interface Event {
  id: number
  member: number
  member_name: string
  type: number | null
  event_type: EventType | null
  datetime: string
  /** End of a period entry (rank, position, function); null = still current or a one-off event. */
  end_date?: string | null
  title?: string
  /** Name of the external system this entry is mirrored from (edit it there), else null. */
  synced_from?: string | null
  /** Rich text (HTML); null for entries shown to parents, whose text has its own endpoint. */
  notes: string | null
  /** Entry shown to parents: text hidden until revealed (fresh confirmation, logged). */
  concealed?: boolean
  has_text?: boolean
  service?: number | null
  service_label?: string | null
  parent_visible?: boolean
  /** First time the entry became visible to parents (they were notified then). */
  published_at?: string | null
  /** Who created the entry; null for entries created before this was recorded. */
  created_by_name: string | null
  created_at: string | null
  updated_by_name?: string | null
  updated_at?: string | null
}

export interface EventCreate {
  member: number
  type: number
  datetime: string
  end_date?: string | null
  title?: string
  notes?: string
  service?: number | null
  parent_visible?: boolean
}

export interface EventListParams {
  member?: number
  service?: number
  type?: number
  parent_visible?: boolean
  ordering?: string
  limit?: number
}

/** An entry as parents see it in the portal (issue #58). */
export interface PortalFeedbackEntry {
  id: number
  date: string
  type: string | null
  service: { date: string, topic: string } | null
  /** Sanitized rich text (HTML). */
  text: string
  /** First name of the author. */
  author: string
  /** Changed after it was first shown; parents were not notified again. */
  edited: boolean
}
