import { computed } from 'vue'
import { moduleEnabled, type ModuleKey } from '@/composables/useClientConfiguration'
import { useModuleNavigation } from '@/composables/useModuleNavigation'
import { useAuthStore } from '@/stores/auth'
import { useSettingsStore } from '@/stores/settings'
import type { SearchShortcut } from '@/types/search'

/** Which module of the search a page belongs to; its hits come first. */
const MODULE_PATHS: [string, string][] = [
  ['/members/document-templates', 'documents'],
  ['/members', 'members'],
  ['/parents', 'parents'],
  ['/inventory', 'inventory'],
  ['/inventur', 'inventory'],
  ['/orders', 'orders'],
  ['/servicebook', 'servicebook'],
  ['/training', 'training'],
  ['/groups', 'groups'],
  ['/lists', 'lists'],
  ['/qualifications', 'qualifications'],
  ['/aufnahme', 'admissions'],
  ['/einsaetze', 'operations'],
  ['/einweisungen', 'operations'],
  ['/geraete', 'equipment'],
  ['/werkstaetten', 'equipment'],
  ['/adressbuch', 'contacts'],
]

export function moduleOfPath(path: string): string {
  return MODULE_PATHS.find(([prefix]) => path === prefix || path.startsWith(`${prefix}/`))?.[1] ?? ''
}

interface ShortcutRule extends SearchShortcut {
  permission: string
  /** Shown only while this optional module is switched on. */
  optional?: ModuleKey
}

const ACTIONS: ShortcutRule[] = [
  { label: 'Mitglied anlegen', description: 'Mitglieder', icon: 'pi pi-user-plus', to: '/members/create', module: 'members', permission: 'members.add_member' },
  { label: 'Elternteil anlegen', description: 'Eltern', icon: 'pi pi-user-plus', to: '/parents/create', module: 'parents', permission: 'members.add_parent' },
  { label: 'Material ausgeben', description: 'Inventar', icon: 'pi pi-box', to: '/inventory/lending', module: 'inventory', permission: 'inventory.add_transaction' },
  { label: 'Bestellung anlegen', description: 'Bestellungen', icon: 'pi pi-shopping-cart', to: '/orders/create', module: 'orders', permission: 'orders.add_order' },
  { label: 'Dienst anlegen', description: 'Dienstbuch', icon: 'pi pi-calendar-plus', to: '/servicebook/create', module: 'servicebook', permission: 'servicebook.add_service' },
  { label: 'E-Mail schreiben', description: 'Kommunikation', icon: 'pi pi-envelope', to: '/emails/compose', module: 'emails', permission: 'members.add_emailmessage' },
  { label: 'Prüfungen in Serie erfassen', description: 'Werkstätten', icon: 'pi pi-check-square', to: '/werkstaetten/serienpruefung', module: 'equipment', permission: 'equipment.add_assetinspection', optional: 'equipment' },
  { label: 'Unfall melden', description: 'Unfallmeldungen', icon: 'pi pi-heart', to: '/unfallmeldungen/neu', module: '', permission: 'accidents.add_accidentreport', optional: 'accidents' },
]

/** Pages and frequent actions this account may open. */
export function useSearchShortcuts() {
  const { areas, settingsItem } = useModuleNavigation()
  const auth = useAuthStore()
  const settings = useSettingsStore()

  const actions = computed<SearchShortcut[]>(() => ACTIONS.filter(action => moduleEnabled(action.optional) && auth.hasPerm(action.permission)))
  /** People, roles, departments and the log live inside the settings but are looked for by name. */
  const accessPages = computed<SearchShortcut[]>(() => settings.accessTabs
    .filter(tab => tab.title !== 'Meine Rechte')
    .map(tab => ({
      label: tab.id === 'people' ? 'Personen (Benutzer & Rechte)' : tab.title,
      description: 'Seite · Einstellungen',
      icon: tab.icon,
      to: `/settings/${tab.id}`,
      module: '',
    })))
  const pages = computed<SearchShortcut[]>(() => [
    // Pages behind a shared entry are looked for by their own names.
    ...areas.value.flatMap(area => area.items.flatMap(item => [...(item.tabs ?? [item]), ...(item.merged ?? [])].map(page => ({
      label: page.label,
      description: `Seite · ${area.label}`,
      icon: item.icon,
      to: page.to,
      module: moduleOfPath(page.to),
    })))),
    { label: settingsItem.value.label, description: 'Seite · Einstellungen', icon: settingsItem.value.icon, to: settingsItem.value.to, module: '' },
    ...accessPages.value,
  ])

  return { actions, pages }
}
