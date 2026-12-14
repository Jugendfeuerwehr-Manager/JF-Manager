import type { AccountRemovalPlan } from '@/types/admin'

/** Confirmation text for removing an account; says plainly what will happen (#46). */
export function accountRemovalMessage(plan: AccountRemovalPlan, username: string): string {
  if (plan.mode === 'delete') {
    return `Am Konto "${username}" hängen keine weiteren Daten. Es wird mit Rollen, Anmeldedaten und Einstellungen vollständig gelöscht. Das lässt sich nicht rückgängig machen.`
  }
  const references = plan.references.map((ref) => `${ref.label} (${ref.count})`).join(', ')
  return (
    `Am Konto "${username}" hängen Verläufe: ${references}. Damit sie stimmig bleiben, wird das Konto sofort anonymisiert statt gelöscht: ` +
    'Name, Kontaktdaten, Rollen und Anmeldedaten werden entfernt, Benutzername und E-Mail werden frei. ' +
    'In den Verläufen erscheint es als "Ehemaliges Konto". Das lässt sich nicht rückgängig machen.'
  )
}
