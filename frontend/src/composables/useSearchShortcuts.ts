import { computed } from 'vue'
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
]

export function moduleOfPath(path: string): string {
  return MODULE_PATHS.find(([prefix]) => path === prefix || path.startsWith(`${prefix}/`))?.[1] ?? ''
}

interface ShortcutRule extends SearchShortcut {
  permission: string
}

const ACTIONS: ShortcutRule[] = [
  { label: 'Mitglied anlegen', description: 'Mitglieder', icon: 'pi pi-user-plus', to: '/members/create', module: 'members', permission: 'members.add_member' },
  { label: 'Elternteil anlegen', description: 'Eltern', icon: 'pi pi-user-plus', to: '/parents/create', module: 'parents', permission: 'members.add_parent' },
  { label: 'Material ausgeben', description: 'Inventar', icon: 'pi pi-box', to: '/inventory?tab=lending', module: 'inventory', permission: 'inventory.add_transaction' },
  { label: 'Bestellung anlegen', description: 'Bestellungen', icon: 'pi pi-shopping-cart', to: '/orders/create', module: 'orders', permission: 'orders.add_order' },
  { label: 'Dienst anlegen', description: 'Dienstbuch', icon: 'pi pi-calendar-plus', to: '/servicebook/create', module: 'servicebook', permission: 'servicebook.add_service' },
  { label: 'E-Mail schreiben', description: 'Kommunikation', icon: 'pi pi-envelope', to: '/emails/compose', module: 'emails', permission: 'members.add_emailmessage' },
]

/** Pages and frequent actions this account may open. */
export function useSearchShortcuts() {
  const { sections } = useModuleNavigation()
  const auth = useAuthStore()
  const settings = useSettingsStore()

  const actions = computed<SearchShortcut[]>(() => ACTIONS.filter(action => auth.hasPerm(action.permission)))
  /** People, roles and departments live inside the settings but are looked for by name. */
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
    ...sections.value.flatMap(section => section.items.map(item => ({
      label: item.label,
      description: `Seite · ${section.label}`,
      icon: item.icon,
      to: item.to,
      module: moduleOfPath(item.to),
    }))),
    ...accessPages.value,
  ])

  return { actions, pages }
}
