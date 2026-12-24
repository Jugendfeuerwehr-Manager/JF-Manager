import type { StatusSeverity } from '@/components/common/StatusBadge.vue'
import type { EvidenceCell, FunctionRow, FunctionPerson, PersonState } from '@/types/readiness'
import { formatDay } from '@/utils/equipmentDue'

const short = (value: string | null) => formatDay(value).replace(/\d\d(\d\d)$/, '$1')

/** Text in the matrix: what counts must be readable without the colour. */
export function cellText(cell: EvidenceCell) {
  if (cell.state === 'missing') return 'fehlt'
  if (cell.state === 'expired') return `seit ${short(cell.until)}`
  if (cell.state === 'future') return `ab ${short(cell.until)}`
  if (cell.via) return cell.until ? `${cell.via}, ${short(cell.until)}` : `über ${cell.via}`
  return cell.until ? short(cell.until) : 'ja'
}

export function cellSentence(cell: EvidenceCell) {
  if (cell.state === 'missing') return 'fehlt'
  if (cell.state === 'expired') return `abgelaufen am ${formatDay(cell.until)}`
  if (cell.state === 'future') return `gültig erst ab ${formatDay(cell.until)}`
  const via = cell.via ? `, erfüllt durch ${cell.via}` : ''
  return (cell.until ? `gültig bis ${formatDay(cell.until)}` : 'vorhanden') + via
}

export const cellSeverity: Record<EvidenceCell['state'], StatusSeverity> = {
  valid: 'success', soon: 'warning', expired: 'danger', future: 'neutral', missing: 'neutral',
}

export function personLabel(state: PersonState, provisional: boolean): { label: string; severity: StatusSeverity } {
  if (state === 'missing') return { label: 'Nicht einsetzbar', severity: 'danger' }
  if (state === 'soon') return { label: 'Läuft bald ab', severity: 'warning' }
  return provisional ? { label: 'Vorläufig', severity: 'warning' } : { label: 'Einsetzbar', severity: 'success' }
}

export function personReason(person: FunctionPerson, row: Pick<FunctionRow, 'types' | 'provisional'>) {
  const relevant = person.evidence.filter((cell) => (person.state === 'missing' ? !['valid', 'soon'].includes(cell.state) : cell.state === 'soon'))
  if (!relevant.length) return row.provisional ? 'Übrige Nachweise gültig, ärztliche Eignung nicht geprüft' : 'Alle Nachweise gültig'
  return relevant.map((cell) => `${row.types.find((type) => type.id === cell.type)?.name ?? 'Nachweis'} ${cellSentence(cell)}`).join('; ')
}

export function demandLabel(row: Pick<FunctionRow, 'needed' | 'available' | 'provisional'>): { label: string; severity: StatusSeverity } {
  const short = row.needed - row.available
  if (short > 0) return { label: short === 1 ? 'Es fehlt eine Person' : `Es fehlen ${short} Personen`, severity: 'danger' }
  return row.provisional ? { label: 'Vorläufig, Eignung nicht geprüft', severity: 'warning' } : { label: 'Bedarf gedeckt', severity: 'success' }
}

/** Same rule as the server: the day stays, a day the target month lacks becomes its last one. */
export function addMonths(value: string, months: number) {
  const [year = 1970, month = 1, day = 1] = value.split('-').map(Number)
  const last = new Date(year, month + months, 0)
  const date = Math.min(day, last.getDate())
  return `${last.getFullYear()}-${String(last.getMonth() + 1).padStart(2, '0')}-${String(date).padStart(2, '0')}`
}
