import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useClientConfiguration, type ModuleKey } from '@/composables/useClientConfiguration'
import { useAuthStore } from '@/stores/auth'
import { useDutiesStore } from '@/stores/duties'

// Planners open the section "Dienste" for the reminders and circles of their department (#57).
const settingsRights = [...['all', 'general', 'email', 'member', 'service', 'order', 'ldap', 'oidc'].map(category => `settings_manager.view_${category}_settings`), 'training.can_manage_training']

/** One of several pages behind the same entry; the page shows them as tabs (AreaTabs). */
export interface NavTab { label: string; to: string; permission?: string }

export interface NavItem {
  /** Name on its own: search, bottom bar, areas with a single page. */
  label: string
  /** Name below the heading of its area, where "Mitglieder › Mitglieder" would say nothing. */
  pageLabel?: string
  icon: string
  to: string
  permission?: string
  own?: 'member' | 'children' | 'duties'
  /** Other addresses that belong to this entry. */
  also?: string[]
  tabs?: NavTab[]
  /** Optional module that can be switched off in the settings (CFG-MOD). */
  module?: ModuleKey
  /** Reached through the tabs of this entry; stands on its own only while that entry is not available. */
  mergeInto?: string
  /** Entries currently behind the tabs of this one; the search still finds them by name. */
  merged?: NavItem[]
}

export interface NavArea { id: string; label: string; icon: string; items: NavItem[] }

const ALL_AREAS: NavArea[] = [
  { id: 'start', label: 'Start', icon: 'pi pi-home', items: [{ label: 'Start', icon: 'pi pi-home', to: '/' }] },
  { id: 'inbox', label: 'Eingang', icon: 'pi pi-inbox', items: [{ label: 'Eingang', icon: 'pi pi-inbox', to: '/eingang' }] },
  // PORTAL-04: only for accounts with a confirmed link to their own records.
  { id: 'own', label: 'Mein Bereich', icon: 'pi pi-user', items: [
    { label: 'Meine Dienste', icon: 'pi pi-calendar-plus', to: '/ich/dienste', own: 'duties' },
    { label: 'Meine Daten', icon: 'pi pi-id-card', to: '/ich/daten', own: 'member' },
    { label: 'Meine Nachweise', icon: 'pi pi-verified', to: '/ich/nachweise', own: 'member', module: 'readiness' },
    { label: 'Meine Kinder', icon: 'pi pi-users', to: '/ich/kinder', own: 'children' },
  ] },
  { id: 'members', label: 'Mitglieder', icon: 'pi pi-users', items: [
    { label: 'Mitglieder', pageLabel: 'Alle Mitglieder', icon: 'pi pi-users', to: '/members', permission: 'view_member' },
    { label: 'Eltern', icon: 'pi pi-user', to: '/parents', permission: 'view_parent' },
    { label: 'Gruppen', icon: 'pi pi-sitemap', to: '/groups', permission: 'members.view_group' },
    { label: 'Listen', icon: 'pi pi-list-check', to: '/lists', permission: 'view_memberlist' },
    { label: 'Ehrungen & Beförderungen', icon: 'pi pi-star', to: '/mitglieder/ehrungen', permission: 'members.view_event', module: 'awards' },
    { label: 'Jahresmeldung', icon: 'pi pi-chart-bar', to: '/mitglieder/jahresmeldung', permission: 'membership.view_annualreport', module: 'annual_report' },
    { label: 'Portal', icon: 'pi pi-id-card', to: '/portal-verwaltung', permission: 'portal.invite_portal_account' },
  ] },
  { id: 'admission', label: 'Aufnahme', icon: 'pi pi-user-plus', items: [
    { label: 'Anträge', icon: 'pi pi-inbox', to: '/aufnahme/antraege', permission: 'admissions.view_application' },
    { label: 'Sitzungen', icon: 'pi pi-users', to: '/aufnahme/sitzungen', permission: 'admissions.view_committeemeeting' },
    { label: 'Voucher', icon: 'pi pi-qrcode', to: '/aufnahme/voucher', permission: 'admissions.view_admissionvoucher' },
    { label: 'Vorlagen', icon: 'pi pi-file-edit', to: '/aufnahme/formulare', tabs: [
      { label: 'Formulare', to: '/aufnahme/formulare', permission: 'admissions.view_admissionform' },
      { label: 'Textbausteine', to: '/aufnahme/textbausteine', permission: 'admissions.view_admissiontextblock' },
    ] },
  ] },
  { id: 'services', label: 'Dienste', icon: 'pi pi-calendar', items: [
    { label: 'Dienstbuch', icon: 'pi pi-book', to: '/servicebook', permission: 'view_service' },
    { label: 'Ausbildung', icon: 'pi pi-calendar', to: '/training', permission: 'view_trainingsession' },
    { label: 'Qualifikationen', icon: 'pi pi-crown', to: '/qualifications', permission: 'view_qualification' },
  ] },
  // Fire-brigade modules ship switched off, so other organisations never see this area.
  { id: 'fire', label: 'Feuerwehr', icon: 'pi pi-bolt', items: [
    { label: 'Einsatzdienst', icon: 'pi pi-bolt', to: '/einsaetze', permission: 'operations.view_operation', module: 'operations', also: ['/einweisungen'] },
    { label: 'Einweisungen', icon: 'pi pi-check-square', to: '/einweisungen', permission: 'operations.view_briefing', module: 'briefings', mergeInto: '/einsaetze' },
    { label: 'Unfallmeldungen', icon: 'pi pi-heart', to: '/unfallmeldungen', permission: 'accidents.add_accidentreport', module: 'accidents' },
    { label: 'Geräte & PSA', icon: 'pi pi-shield', to: '/geraete', permission: 'equipment.view_asset', module: 'equipment' },
    { label: 'Werkstätten', icon: 'pi pi-wrench', to: '/werkstaetten', permission: 'equipment.view_asset', module: 'equipment' },
  ] },
  { id: 'material', label: 'Material', icon: 'pi pi-box', items: [
    { label: 'Inventar', pageLabel: 'Übersicht', icon: 'pi pi-home', to: '/inventory', permission: 'view_item' },
    { label: 'Ausgabe', icon: 'pi pi-user-plus', to: '/inventory/lending', permission: 'view_item' },
    { label: 'Ausgegeben', icon: 'pi pi-users', to: '/inventory/loans', permission: 'view_item' },
    { label: 'Bestand', icon: 'pi pi-box', to: '/inventory/stock', permission: 'view_item' },
    { label: 'Bestellungen', icon: 'pi pi-shopping-cart', to: '/orders', permission: 'view_order', also: ['/inventory/orders'] },
    { label: 'Inventur', icon: 'pi pi-clipboard', to: '/inventur', permission: 'stocktaking.view_stockcount' },
    { label: 'Stammdaten', icon: 'pi pi-sliders-h', to: '/inventory/items', tabs: [
      { label: 'Artikel', to: '/inventory/items', permission: 'view_item' },
      { label: 'Lagerorte', to: '/inventory/locations', permission: 'view_item' },
      { label: 'Kategorien', to: '/inventory/categories', permission: 'view_item' },
      { label: 'Buchungsverlauf', to: '/inventory/history', permission: 'view_item' },
    ] },
  ] },
  { id: 'messages', label: 'Nachrichten', icon: 'pi pi-envelope', items: [
    { label: 'E-Mail schreiben', icon: 'pi pi-envelope', to: '/emails/compose', permission: 'view_emailmessage' },
    { label: 'E-Mail-Verlauf', pageLabel: 'Verlauf', icon: 'pi pi-history', to: '/emails/history', permission: 'view_emailmessage' },
    { label: 'Adressbuch', icon: 'pi pi-address-book', to: '/adressbuch', permission: 'contacts.view_contact', module: 'contacts' },
  ] },
  { id: 'mpf', label: 'MPF-Anbindung', icon: 'pi pi-link', items: [
    { label: 'MPF-Anbindung', icon: 'pi pi-link', to: '/verwaltung/mpf', permission: 'external_sync.view_syncjob', module: 'mpf', also: ['/roles/mpf'] },
    { label: 'Benutzer aus MPF', icon: 'pi pi-sync', to: '/roles/mpf', permission: 'departments.can_assign_roles', module: 'mpf', mergeInto: '/verwaltung/mpf' },
  ] },
]

const SETTINGS: NavItem = { label: 'Einstellungen', icon: 'pi pi-cog', to: '/settings' }
/** Shown instead of the settings to accounts that only find their own rights there. */
const OWN_RIGHTS: NavItem = { label: 'Meine Rechte', icon: 'pi pi-shield', to: '/settings/people' }

/** Rights that open more in the settings than the own rights. */
const accessRights = ['users.view_customuser', 'departments.view_roletemplate', 'departments.can_assign_roles', 'departments.can_delegate_roles']

const covers = (target: string, path: string) => path === target || (target !== '/' && path.startsWith(`${target}/`))

/** The entry a page belongs to; the longest matching address wins (/inventory/items is not the overview). */
export function itemOfPath(items: NavItem[], path: string): NavItem | null {
  let best: NavItem | null = null
  let length = 0
  for (const item of items) {
    for (const target of [item.to, ...(item.also ?? []), ...(item.tabs ?? []).map(tab => tab.to)]) {
      if (target.length <= length || !covers(target, path)) continue
      best = item
      length = target.length
    }
  }
  return best
}

/** The modules this account may open; used by the navigation and the global search. */
export function useModuleNavigation() {
  const { configuration, moduleEnabled } = useClientConfiguration()
  const auth = useAuthStore()
  const duties = useDutiesStore()
  const route = useRoute()

  /** Organisations may rename members, servicebook and training. */
  function renamed(item: NavItem): NavItem {
    if (item.to === '/members') return { ...item, label: configuration.member_label, pageLabel: `Alle ${configuration.member_label}` }
    if (item.to === '/servicebook') return { ...item, label: configuration.service_label }
    if (item.to === '/training') return { ...item, label: configuration.training_label }
    return item
  }

  /** "Meine Dienste" also belongs to staff who are asked for a service without an own member record. */
  function ownVisible(own: NonNullable<NavItem['own']>): boolean {
    if (own === 'duties') return !!auth.linkedPerson?.member || duties.duties.length > 0
    return !!auth.linkedPerson?.[own]
  }

  const permitted = (entry: { permission?: string }) => !entry.permission || auth.hasPerm(entry.permission)

  /** The entry as this account may use it, or nothing. */
  function allowed(item: NavItem): NavItem[] {
    if (!moduleEnabled(item.module)) return []
    if (item.own && !ownVisible(item.own)) return []
    if (!permitted(item)) return []
    if (!item.tabs) return [renamed(item)]
    const tabs = item.tabs.filter(permitted)
    return tabs[0] ? [{ ...item, to: tabs[0].to, tabs }] : []
  }

  /** An entry behind the tabs of another one only shows up while that one is missing. */
  function unfolded(items: NavItem[]): NavItem[] {
    const targets = new Set(items.map(item => item.to))
    const isMerged = (item: NavItem) => !!item.mergeInto && targets.has(item.mergeInto)
    return items.filter(item => !isMerged(item)).map((item) => {
      const merged = items.filter(entry => isMerged(entry) && entry.mergeInto === item.to)
      return merged.length ? { ...item, merged } : item
    })
  }

  const areas = computed<NavArea[]>(() => ALL_AREAS
    .map(area => ({
      ...area,
      label: area.id === 'members' ? configuration.member_label : area.label,
      items: unfolded(area.items.flatMap(allowed)),
    }))
    .filter(area => area.items.length))

  const settingsItem = computed<NavItem>(() => {
    // The log lies in the settings, too; it needs access to the whole organisation (router guard).
    const opensLog = auth.isOrgWide && auth.hasPerm('members.view_event')
    return opensLog || [...settingsRights, ...accessRights].some(permission => auth.hasPerm(permission)) ? SETTINGS : OWN_RIGHTS
  })

  const activeItem = computed(() => itemOfPath(areas.value.flatMap(area => area.items), route.path))
  const activeArea = computed(() => areas.value.find(area => area.items.some(item => item === activeItem.value)) ?? null)

  return { areas, settingsItem, activeItem, activeArea }
}
