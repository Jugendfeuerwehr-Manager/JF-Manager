/**
 * Own fields of document templates: names, pasted spreadsheet cells and the request for the server.
 */
import type { CustomFieldEntry, DocumentCustomField, DocumentEntries, DocumentRecipient } from '@/types/documents'

/** Same limit as `MAX_ENTRY_LENGTH` in the backend's serializer. */
export const MAX_ENTRY_LENGTH = 1000

/** `jahr_der_ehrung` → "Jahr der ehrung": all that is known about the field is its name in the file. */
export function customFieldLabel(key: string): string {
  const text = key.replace(/_+/g, ' ').trim()
  return text.charAt(0).toLocaleUpperCase('de') + text.slice(1)
}

/**
 * Cells copied from a spreadsheet: tabs between columns, line breaks between rows. A cell that contains
 * either is wrapped in quotes, with quotes inside doubled.
 */
export function parseSpreadsheetCells(text: string): string[][] {
  const source = text.replace(/\r\n?/g, '\n').replace(/\n$/, '')
  const rows: string[][] = [[]]
  let position = 0
  while (position <= source.length) {
    const quoted = /^"((?:[^"]|"")*)"(?=\t|\n|$)/.exec(source.slice(position))
    const isWrapped = quoted !== null && /[\t\n]/.test(quoted[1]!)
    const raw = isWrapped ? quoted[0] : /^[^\t\n]*/.exec(source.slice(position))![0]
    rows[rows.length - 1]!.push(isWrapped ? quoted[1]!.replace(/""/g, '"') : raw.trim())
    position += raw.length
    if (source[position] === '\n') rows.push([])
    position += 1
  }
  return rows
}

export function emptyEntry(): CustomFieldEntry {
  return { mode: 'shared', shared: '', individual: {} }
}

/** Every field is mentioned, also when it stays empty: the server refuses fields nobody was asked for. */
export function toDocumentEntries(
  fields: DocumentCustomField[],
  entries: Record<string, CustomFieldEntry>,
  recipients: DocumentRecipient[],
): DocumentEntries {
  const result: DocumentEntries = { shared_values: {}, member_values: {} }
  for (const { key } of fields) {
    const entry = entries[key] ?? emptyEntry()
    if (entry.mode === 'shared') {
      result.shared_values[key] = entry.shared
      continue
    }
    for (const { id } of recipients) {
      result.member_values[id] = { ...result.member_values[id], [key]: entry.individual[id] ?? '' }
    }
  }
  return result
}

/** How many places in the finished document stay empty. */
export function countEmpty(
  fields: DocumentCustomField[],
  entries: Record<string, CustomFieldEntry>,
  recipients: DocumentRecipient[],
): number {
  return fields.reduce((total, { key }) => {
    const entry = entries[key] ?? emptyEntry()
    if (entry.mode === 'shared') return total + (entry.shared.trim() ? 0 : 1)
    return total + recipients.filter(({ id }) => !entry.individual[id]?.trim()).length
  }, 0)
}
