import type { SettingsNavGroup, SettingsPageId } from '@/types/settings'

export interface SettingsHit {
  label: string
  /** Where the setting is, e.g. "Dienste & Übungen · Dienste". */
  place: string
  icon: string
  to: string
}

/** Single settings people look for by name, with other words for the same thing. */
const FIELDS: { page: SettingsPageId; label: string; words?: string }[] = [
  { page: 'people', label: 'Neues Konto anlegen', words: 'benutzer hinzufügen' },
  { page: 'people', label: 'Rolle vergeben', words: 'rechte berechtigung zuweisen' },
  { page: 'people', label: 'Zwei-Faktor-Anmeldung zurücksetzen', words: '2fa mfa authenticator passkey' },
  { page: 'people', label: 'Passwort einer Person ändern', words: 'kennwort' },
  { page: 'roles', label: 'Rechte einer Rolle', words: 'berechtigung vorlage gruppe' },
  { page: 'departments', label: 'Abteilung anlegen', words: 'standort team' },
  { page: 'security', label: 'Automatische Abmeldung', words: 'sitzung timeout inaktivität dauer' },
  { page: 'oidc', label: 'Single Sign-On', words: 'sso oidc entra keycloak authentik anmeldedienst' },
  { page: 'ldap', label: 'LDAP-Server', words: 'active directory verzeichnis' },
  { page: 'general', label: 'Name der Anwendung', words: 'titel website' },
  { page: 'general', label: 'Logo', words: 'bild wappen' },
  { page: 'general', label: 'Farbe', words: 'farbschema design' },
  { page: 'vocabulary', label: 'Modulnamen und Bezeichnungen', words: 'mitglieder dienste betreuende trainer ausbilder umbenennen' },
  { page: 'modules', label: 'Jahresmeldung abschalten', words: 'modul ausschalten statistik djf jugendfeuerwehr verein sport' },
  { page: 'login', label: 'Texte der Anmeldeseite', words: 'login begrüßung' },
  { page: 'privacy', label: 'Impressum', words: 'rechtliches' },
  { page: 'privacy', label: 'Datenschutzerklärung', words: 'dsgvo' },
  { page: 'privacy', label: 'Einwilligungsarten', words: 'dsgvo foto zustimmung' },
  { page: 'privacy', label: 'Aufbewahrungsfristen', words: 'löschen löschfrist verschlüsselung' },
  { page: 'member', label: 'Hinweis bei Fehlzeiten', words: 'alarm schwellenwert ausrufezeichen' },
  { page: 'member', label: 'Mitgliedstatus', words: 'aktiv passiv stufen' },
  { page: 'member', label: 'Zusatzfelder', words: 'eigene felder' },
  { page: 'member', label: 'Mehrere Gruppen pro Mitglied', words: 'gruppen' },
  { page: 'member', label: 'Handykarten', words: 'karte mobil angaben' },
  { page: 'member', label: 'Mitglieder abgleichen', words: 'synchronisation import' },
  { page: 'member', label: 'Eintragstypen', words: 'protokoll' },
  { page: 'service', label: 'Übliche Zeiten der Dienste', words: 'beginn ende uhrzeit standard' },
  { page: 'service', label: 'Titel in Push-Mitteilungen', words: 'sperrbildschirm' },
  { page: 'service', label: 'Kalender-Abo', words: 'ical webcal kalender' },
  { page: 'service', label: 'Rückmeldungen und Erinnerungen', words: 'zusage absage teilnahme' },
  { page: 'service', label: 'Personenkreise', words: 'betreuer jugendleiter' },
  { page: 'training', label: 'Standards für neue Übungen', words: 'bausteindauer training' },
  { page: 'order', label: 'E-Mail des Gerätewarts', words: 'bestellung benachrichtigung' },
  { page: 'email', label: 'E-Mail-Server', words: 'smtp port absender tls' },
  { page: 'email', label: 'Test-E-Mail senden', words: 'verbindung prüfen' },
  { page: 'push', label: 'Push-Mitteilungen', words: 'versandschlüssel vapid' },
  { page: 'email-templates', label: 'Texte der E-Mails', words: 'vorlage layout kopfzeile' },
  { page: 'operations', label: 'Letzte Sicherung', words: 'backup' },
  { page: 'operations', label: 'Version', words: 'update' },
  { page: 'catalog', label: 'Herkunft und Regeln eines Feldes', words: 'umgebungsvariable env gesperrt' },
]

function normalize(text: string): string {
  return text.toLocaleLowerCase('de').trim()
}

/** Pages first, then single settings; only what the navigation of this account offers. */
export function searchSettings(groups: SettingsNavGroup[], query: string): SettingsHit[] {
  const words = normalize(query).split(/\s+/).filter(Boolean)
  if (!words.length) return []
  const hits = (text: string) => words.every(word => normalize(text).includes(word))
  const places = groups.flatMap(group => group.topics.flatMap(topic => topic.pages.map(page => ({ topic, page }))))

  const pages = places
    .filter(({ topic, page }) => hits(`${topic.title} ${page.title} ${page.description}`))
    .map(({ topic, page }): SettingsHit => ({ label: page.title, place: topic.title === page.title ? page.description : topic.title, icon: page.icon, to: `/settings/${page.id}` }))
  const fields = FIELDS.flatMap((field): SettingsHit[] => {
    if (!hits(`${field.label} ${field.words ?? ''}`)) return []
    const place = places.find(entry => entry.page.id === field.page)
    if (!place) return []
    const { topic, page } = place
    return [{ label: field.label, place: topic.title === page.title ? topic.title : `${topic.title} · ${page.title}`, icon: page.icon, to: `/settings/${page.id}` }]
  })
  return [...pages, ...fields]
}
