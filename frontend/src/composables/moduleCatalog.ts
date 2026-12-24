import type { ModuleKey } from './useClientConfiguration'

/**
 * How the module switches are presented in Einstellungen → Module: grouped, with the places a module shows up in
 * and what it borrows from other modules. Labels and descriptions themselves come from the server catalog.
 */
export interface ModuleInfo {
  group: 'fire' | 'general' | 'connection'
  places: string[]
  /** Proof of concept: ships switched off and is marked in the settings. */
  preview?: boolean
  /** Shown while another module this one uses is switched off. */
  needs?: { module: ModuleKey; text: string }[]
}

export const MODULE_GROUPS: { key: ModuleInfo['group']; label: string }[] = [
  { key: 'fire', label: 'Feuerwehr' },
  { key: 'general', label: 'Allgemein' },
  { key: 'connection', label: 'Anbindung' },
]

export const MODULE_INFO: Record<ModuleKey, ModuleInfo> = {
  operations: {
    group: 'fire',
    preview: true,
    places: ['Feuerwehr › Einsatzdienst', 'Dashboard'],
    needs: [{ module: 'equipment', text: 'Ohne „Geräte & PSA“ lassen sich keine Fahrzeuge, Atemschutzgeräte oder eingesetzten Geräte zuordnen.' }],
  },
  briefings: { group: 'fire', preview: true, places: ['Feuerwehr › Einsatzdienst › Einweisungen', 'Dashboard'] },
  readiness: { group: 'fire', preview: true, places: ['Dienste › Qualifikationen › Einsatzbereitschaft', 'Mein Bereich › Meine Nachweise', 'Dashboard'] },
  accidents: { group: 'fire', preview: true, places: ['Feuerwehr › Unfallmeldungen', 'Einsatz und Übung › Unfall melden', 'Dashboard'] },
  equipment: {
    group: 'fire',
    preview: true,
    places: ['Feuerwehr › Geräte & PSA', 'Feuerwehr › Werkstätten', 'Mitgliedsprofil › Ausrüstung', 'Scannen', 'Dashboard'],
  },
  awards: { group: 'fire', preview: true, places: ['Mitglieder › Ehrungen & Beförderungen', 'Dashboard'] },
  annual_report: { group: 'fire', places: ['Mitglieder › Jahresmeldung'] },
  contacts: { group: 'general', preview: true, places: ['Kommunikation › Adressbuch', 'Geräte › Hersteller und Lieferant'] },
  pdf_annotations: { group: 'general', places: ['Dateivorschau'] },
  mpf: { group: 'connection', preview: true, places: ['Verwaltung › MPF-Anbindung', 'Hinweis „mit MPF abgeglichen“'] },
}
