import type { ModuleKey } from './useClientConfiguration'

/**
 * How the module switches are presented in Einstellungen → Module: grouped, with the places a module shows up in
 * and what it borrows from other modules. Labels and descriptions themselves come from the server catalog.
 */
export interface ModuleInfo {
  group: 'fire' | 'general' | 'connection'
  places: string[]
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
    places: ['Feuerwehr › Einsatzdienst', 'Mein Bereich › Im Einsatz einbuchen', 'Dashboard'],
    needs: [{ module: 'equipment', text: 'Ohne „Geräte & PSA“ lassen sich keine Fahrzeuge, Atemschutzgeräte oder eingesetzten Geräte zuordnen.' }],
  },
  briefings: { group: 'fire', places: ['Feuerwehr › Einsatzdienst › Einweisungen', 'Dashboard'] },
  equipment: {
    group: 'fire',
    places: ['Feuerwehr › Geräte & PSA', 'Feuerwehr › Werkstätten', 'Mitgliedsprofil › Ausrüstung', 'Scannen', 'Dashboard'],
  },
  awards: { group: 'fire', places: ['Mitglieder › Ehrungen & Beförderungen', 'Dashboard'] },
  annual_report: { group: 'fire', places: ['Mitglieder › Jahresmeldung'] },
  contacts: { group: 'general', places: ['Kommunikation › Adressbuch', 'Geräte › Hersteller und Lieferant'] },
  pdf_annotations: { group: 'general', places: ['Dateivorschau'] },
  mpf: { group: 'connection', places: ['Verwaltung › MPF-Anbindung', 'Hinweis „mit MPF abgeglichen“'] },
}
