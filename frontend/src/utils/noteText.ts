import type { Event } from '@/types/events'

/** Plain-text preview of an entry's rich text for tables and tooltips (issue #58). */
export function noteExcerpt(entry: Pick<Event, 'notes' | 'concealed'>): string {
  if (entry.concealed) return 'Für Eltern sichtbar – Text verschlüsselt'
  if (!entry.notes) return ''
  const doc = new DOMParser().parseFromString(entry.notes.replace(/<\/(p|li|blockquote)>/g, '$& '), 'text/html')
  return (doc.body.textContent ?? '').replace(/\s+/g, ' ').trim()
}
