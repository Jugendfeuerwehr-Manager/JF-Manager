/** The settings of a service in a few words, for the participants page and the collapsed settings on a phone. */
import type { ParticipationConfig, ParticipationMode, WaitlistMode } from '@/api/participation'
import { hoursLabel } from '@/utils/duties'
import { formatDeadline } from '@/utils/portalSessions'

export type SettingsKey = 'template' | 'mode' | 'deadlines' | 'places' | 'staff' | 'reminders' | 'slots' | 'eligibility' | 'note'

export const MODE_LABELS: Record<ParticipationMode, string> = { opt_out: 'Abmeldung', opt_in: 'Anmeldung', assignment: 'Zuteilung' }

export const modeText: Record<ParticipationMode, string> = {
  opt_out: 'Alle sind eingeplant und melden sich ab.',
  opt_in: 'Wer kommen möchte, meldet sich an.',
  assignment: 'Interessierte bewerben sich, ihr teilt zu.',
}

export function placesText(mode: ParticipationMode, capacity: number | null, waitlist: WaitlistMode): string {
  if (mode === 'opt_out') return 'unbegrenzt'
  if (capacity === null) return 'unbegrenzt'
  const places = capacity === 1 ? '1 Platz' : `${capacity} Plätze`
  return mode === 'assignment' ? places : `${places}, Warteliste rückt ${waitlist === 'auto' ? 'automatisch' : 'von Hand'} nach`
}

/** The deadline that matters for the mode, for one line on the phone. */
export function deadlineText(config: ParticipationConfig): string {
  const { registration_closes_at: registration, cancellation_closes_at: cancellation } = config.effective
  if (config.mode === 'opt_out') return `Abmeldung bis ${formatDeadline(cancellation)}`
  return `${config.mode === 'assignment' ? 'Bewerbung' : 'Anmeldung'} bis ${formatDeadline(registration)}`
}

export interface SummaryRow { key: SettingsKey, label: string, value: string }

/** `staffLabel` is what the organisation calls its staff. */
export function summaryRows(config: ParticipationConfig, staffLabel: string): SummaryRow[] {
  const { effective } = config
  const deadlines = config.mode === 'opt_out'
    ? `${deadlineText(config)} Uhr`
    : `${deadlineText(config)} Uhr, Abmeldung bis ${formatDeadline(effective.cancellation_closes_at)} Uhr`
  const rows: SummaryRow[] = [
    { key: 'mode', label: 'Modus', value: `${MODE_LABELS[config.mode]}: ${modeText[config.mode]}` },
    { key: 'deadlines', label: 'Fristen', value: deadlines },
  ]
  if (config.mode !== 'opt_out') rows.push({ key: 'places', label: 'Plätze', value: placesText(config.mode, config.capacity, config.waitlist_mode) })
  rows.push(
    { key: 'staff', label: staffLabel, value: effective.staff_request ? `Antwort bis ${formatDeadline(effective.staff_response_closes_at)} Uhr` : 'werden nicht gefragt' },
    { key: 'eligibility', label: 'Wer darf teilnehmen', value: config.eligibility_summary ?? 'alle der Zielgruppe' },
    { key: 'note', label: 'Portal', value: `${config.portal_visible ? 'sichtbar' : 'nicht sichtbar'}${config.public_note ? `, Hinweis: ${config.public_note}` : ''}` },
  )
  return rows
}

export function remindersSummary(open: number[], start: number[]): string {
  if (!open.length && !start.length) return 'keine'
  const list = (hours: number[]) => hours.map(hoursLabel).join(', ')
  return [open.length ? `${list(open)} vor der Frist` : '', start.length ? `${list(start)} vor Beginn` : ''].filter(Boolean).join('; ')
}
