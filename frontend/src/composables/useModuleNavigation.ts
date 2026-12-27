import { computed } from 'vue'
import { useClientConfiguration } from '@/composables/useClientConfiguration'
import { useAuthStore } from '@/stores/auth'
import { useDutiesStore } from '@/stores/duties'

// Planners open the section "Dienste" for the reminders and circles of their department (#57).
const settingsRights = [...['all', 'general', 'email', 'member', 'service', 'order', 'ldap', 'oidc'].map(category => `settings_manager.view_${category}_settings`), 'training.can_manage_training']
export interface NavItem { label: string; icon: string; to: string; permission?: string; admin?: boolean; own?: 'member' | 'children' | 'duties' }
const allSections: { label: string; items: NavItem[] }[] = [
  // PORTAL-04: only for accounts with a confirmed link to their own records.
  { label: 'Mein Bereich', items: [
    { label: 'Meine Dienste', icon: 'pi pi-calendar-plus', to: '/ich/dienste', own: 'duties' },
    { label: 'Meine Daten', icon: 'pi pi-id-card', to: '/ich/daten', own: 'member' },
    { label: 'Meine Kinder', icon: 'pi pi-users', to: '/ich/kinder', own: 'children' },
  ] },
  { label: 'Überblick', items: [{ label: 'Dashboard', icon: 'pi pi-home', to: '/' }, { label: 'Eingang', icon: 'pi pi-inbox', to: '/eingang' }] },
  { label: 'Mitglieder', items: [
    { label: 'Mitglieder', icon: 'pi pi-users', to: '/members', permission: 'view_member' },
    { label: 'Eltern', icon: 'pi pi-user', to: '/parents', permission: 'view_parent' },
    { label: 'Portal', icon: 'pi pi-id-card', to: '/portal-verwaltung', permission: 'portal.invite_portal_account' },
    { label: 'Gruppen', icon: 'pi pi-sitemap', to: '/groups', permission: 'members.view_group' },
    { label: 'Listen', icon: 'pi pi-list-check', to: '/lists', permission: 'view_memberlist' },
    { label: 'Jahresmeldung', icon: 'pi pi-chart-bar', to: '/mitglieder/jahresmeldung', permission: 'membership.view_annualreport' },
  ] },
  { label: 'Aufnahme', items: [
    { label: 'Anträge', icon: 'pi pi-inbox', to: '/aufnahme/antraege', permission: 'admissions.view_application' },
    { label: 'Sitzungen', icon: 'pi pi-users', to: '/aufnahme/sitzungen', permission: 'admissions.view_committeemeeting' },
    { label: 'Voucher', icon: 'pi pi-qrcode', to: '/aufnahme/voucher', permission: 'admissions.view_admissionvoucher' },
    { label: 'Formulare', icon: 'pi pi-file-edit', to: '/aufnahme/formulare', permission: 'admissions.view_admissionform' },
    { label: 'Textbausteine', icon: 'pi pi-align-left', to: '/aufnahme/textbausteine', permission: 'admissions.view_admissiontextblock' },
  ] },
  { label: 'Dienste', items: [
    { label: 'Dienstbuch', icon: 'pi pi-book', to: '/servicebook', permission: 'view_service' },
    { label: 'Ausbildung', icon: 'pi pi-calendar', to: '/training', permission: 'view_trainingsession' },
    { label: 'Qualifikationen', icon: 'pi pi-crown', to: '/qualifications', permission: 'view_qualification' },
  ] },
  { label: 'Material', items: [
    { label: 'Inventar', icon: 'pi pi-box', to: '/inventory', permission: 'view_item' },
    { label: 'Inventur', icon: 'pi pi-clipboard', to: '/inventur', permission: 'stocktaking.view_stockcount' },
  ] },
  { label: 'Kommunikation', items: [
    { label: 'E-Mails schreiben', icon: 'pi pi-envelope', to: '/emails/compose', permission: 'view_emailmessage' },
    { label: 'E-Mail-Verlauf', icon: 'pi pi-history', to: '/emails/history', permission: 'view_emailmessage' },
  ] },
  { label: 'Verwaltung', items: [
    { label: 'Protokoll', icon: 'pi pi-list', to: '/log', permission: 'members.view_event' },
    { label: 'Einstellungen', icon: 'pi pi-cog', to: '/settings' },
  ] },
]

/** Shown instead of the settings to accounts that only find their own rights there. */
const OWN_RIGHTS: NavItem = { label: 'Meine Rechte', icon: 'pi pi-shield', to: '/settings/people' }

/** Rights that open more in the settings than the own rights. */
const accessRights = ['users.view_customuser', 'departments.view_roletemplate', 'departments.can_assign_roles', 'departments.can_delegate_roles']

/** The modules this account may open; used by the navigation and the global search. */
export function useModuleNavigation() {
  const { configuration } = useClientConfiguration()
  const auth = useAuthStore()
  const duties = useDutiesStore()

  function labelOf(item: NavItem): string {
    const vocabulary: Record<string, string> = {
      '/members': configuration.member_label,
      '/servicebook': configuration.service_label,
      '/training': configuration.training_label,
    }
    return vocabulary[item.to] || item.label
  }

  /** "Meine Dienste" also belongs to staff who are asked for a service without an own member record. */
  function ownVisible(own: NonNullable<NavItem['own']>): boolean {
    if (own === 'duties') return !!auth.linkedPerson?.member || duties.duties.length > 0
    return !!auth.linkedPerson?.[own]
  }

  function mayOpen(item: NavItem): boolean {
    if (item.own && !ownVisible(item.own)) return false
    if (!item.permission) return true
    return auth.hasPerm(item.permission)
  }

  function opensSettings(): boolean {
    return [...settingsRights, ...accessRights].some(permission => auth.hasPerm(permission))
  }

  const sections = computed(() => allSections
    .map(section => ({
      ...section,
      items: section.items.filter(mayOpen).map(item => (
        item.to === '/settings' && !opensSettings() ? OWN_RIGHTS : { ...item, label: labelOf(item) }
      )),
    }))
    .filter(section => section.items.length))

  return { sections }
}
