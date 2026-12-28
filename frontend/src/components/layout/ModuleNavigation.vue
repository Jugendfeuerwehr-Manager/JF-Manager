<template>
  <nav aria-label="Alle Module" class="module-navigation">
    <label class="nav-search"><i class="pi pi-search" aria-hidden="true"></i><input v-model="search" type="search" placeholder="Modul finden …" aria-label="Module durchsuchen" /></label>
    <section v-for="section in visibleSections" :key="section.label" class="nav-section">
      <h2>{{ section.label }}</h2>
      <router-link v-for="item in section.items" :key="item.to" :to="item.to" class="nav-link" :class="{ active: isActive(item.to) }" :aria-current="isActive(item.to) ? 'page' : undefined" @click="$emit('navigate')">
        <!-- The number is shown visually; screen readers hear the sentence inside the label, so the
             name reads "Portal, 1 offener Antrag" without a gap before the comma. -->
        <i :class="item.icon" aria-hidden="true"></i><span>{{ item.label }}<span v-if="countSentence(item.to)" class="sr-only">{{ countSentence(item.to) }}</span></span>
        <span v-if="item.to === '/eingang' && inbox.counts.total > 0" class="nav-badge" aria-hidden="true">{{ inbox.counts.total }}</span>
        <span v-if="item.to === '/ich/dienste' && duties.openCount > 0" class="nav-badge" aria-hidden="true">{{ duties.openCount }}</span>
        <span v-if="item.to === '/portal-verwaltung' && requestCount > 0" class="nav-badge" aria-hidden="true">{{ requestCount }}</span>
      </router-link>
    </section>
    <p v-if="!visibleSections.length" class="nav-empty">Kein passendes Modul gefunden.</p>
  </nav>
</template>
<script setup lang="ts">
import { computed, ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useDutiesStore } from '@/stores/duties'
import { useInboxStore } from '@/stores/inbox'
import { openAnswersText } from '@/utils/duties'
import { useClientConfiguration, type ModuleKey } from '@/composables/useClientConfiguration'
defineEmits<{ navigate: [] }>()
const { configuration, refresh, moduleEnabled } = useClientConfiguration()
onMounted(() => { void refresh().catch(() => { /* Existing labels remain usable when offline. */ }) })
const route = useRoute()
const auth = useAuthStore()
const inbox = useInboxStore()
const duties = useDutiesStore()
const search = ref('')
const requestCount = computed(() => inbox.counts.by_category?.requests ?? 0)
// Planners open the section "Dienste" for the reminders and circles of their department (#57).
const settingsRights = [...['all', 'general', 'email', 'member', 'service', 'order', 'ldap', 'oidc'].map(category => `settings_manager.view_${category}_settings`), 'training.can_manage_training']
// `mergeInto`: an area with tabs shows one entry; the tab's own entry only appears when the area's main entry is not
// available (module off or no right), so nobody loses access.
interface NavItem { label: string; icon: string; to: string; permission?: string; admin?: boolean; own?: 'member' | 'children' | 'duties'; module?: ModuleKey; mergeInto?: string }
interface ShownItem extends NavItem { also: string[]; keywords: string }
const sections: { label: string; items: NavItem[] }[] = [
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
    { label: 'Ehrungen & Beförderungen', icon: 'pi pi-star', to: '/mitglieder/ehrungen', permission: 'members.view_event', module: 'awards' },
    { label: 'Jahresmeldung', icon: 'pi pi-chart-bar', to: '/mitglieder/jahresmeldung', permission: 'membership.view_annualreport', module: 'annual_report' },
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
  // Fire-brigade areas side by side; each can be switched off in Einstellungen → Module. "Stück finden" is the scan
  // button in the area header and in the mobile top bar, so it needs no entry of its own.
  { label: 'Feuerwehr', items: [
    { label: 'Einsatzdienst', icon: 'pi pi-bolt', to: '/einsaetze', permission: 'operations.view_operation', module: 'operations' },
    { label: 'Einweisungen', icon: 'pi pi-check-square', to: '/einweisungen', permission: 'operations.view_briefing', module: 'briefings', mergeInto: '/einsaetze' },
    { label: 'Unfallmeldungen', icon: 'pi pi-heart', to: '/unfallmeldungen', permission: 'accidents.add_accidentreport', module: 'accidents' },
    { label: 'Geräte & PSA', icon: 'pi pi-shield', to: '/geraete', permission: 'equipment.view_asset', module: 'equipment' },
    { label: 'Werkstätten', icon: 'pi pi-wrench', to: '/werkstaetten', permission: 'equipment.view_asset', module: 'equipment' },
  ] },
  { label: 'Material', items: [
    { label: 'Inventar', icon: 'pi pi-box', to: '/inventory', permission: 'view_item' },
    { label: 'Inventur', icon: 'pi pi-clipboard', to: '/inventur', permission: 'stocktaking.view_stockcount' },
  ] },
  { label: 'Kommunikation', items: [
    { label: 'E-Mails schreiben', icon: 'pi pi-envelope', to: '/emails/compose', permission: 'view_emailmessage' },
    { label: 'E-Mail-Verlauf', icon: 'pi pi-history', to: '/emails/history', permission: 'view_emailmessage' },
    { label: 'Adressbuch', icon: 'pi pi-address-book', to: '/adressbuch', permission: 'contacts.view_contact', module: 'contacts' },
  ] },
  { label: 'Verwaltung', items: [
    { label: 'Protokoll', icon: 'pi pi-list', to: '/log', permission: 'members.view_event' },
    { label: 'Benutzer & Rechte', icon: 'pi pi-shield', to: '/users' },
    { label: 'MPF-Anbindung', icon: 'pi pi-link', to: '/verwaltung/mpf', permission: 'external_sync.view_syncjob', module: 'mpf' },
    { label: 'Benutzer aus MPF', icon: 'pi pi-sync', to: '/roles/mpf', permission: 'departments.can_assign_roles', module: 'mpf', mergeInto: '/verwaltung/mpf' },
    { label: 'Einstellungen', icon: 'pi pi-cog', to: '/settings', permission: 'settings_manager.view_all_settings' },
  ] },
]
const vocabularyLabel = (item: NavItem) => ({ '/members': configuration.member_label, '/servicebook': configuration.service_label, '/training': configuration.training_label }[item.to] || item.label)
const allowed = (item: NavItem) =>
  (!item.own || ownVisible(item.own)) &&
  moduleEnabled(item.module) &&
  (!item.permission || (item.to === '/settings' ? settingsRights.some(permission => auth.hasPerm(permission)) : auth.hasPerm(item.permission)))
// Entries the user may open, with tab entries folded into their area entry.
const shownSections = computed(() => sections.map(section => {
  const items = section.items.filter(allowed)
  const targets = new Set(items.map(item => item.to))
  return {
    ...section,
    items: items.filter(item => !item.mergeInto || !targets.has(item.mergeInto)).map((item): ShownItem => {
      const merged = items.filter(other => other.mergeInto === item.to)
      return { ...item, label: vocabularyLabel(item), also: merged.map(other => other.to), keywords: [item.label, ...merged.map(other => other.label)].join(' ').toLocaleLowerCase('de') }
    }),
  }
}))
const visibleSections = computed(() => {
  const needle = search.value.trim().toLocaleLowerCase('de')
  return shownSections.value.map(section => ({ ...section, items: section.items.filter(item => !needle || item.label.toLocaleLowerCase('de').includes(needle) || item.keywords.includes(needle)) })).filter(section => section.items.length)
})
const matches = (target: string) => route.path === target || (target !== '/' && route.path.startsWith(`${target}/`))
// The most specific entry wins, so /roles/mpf highlights "MPF-Anbindung" and not "Rollen und Rechte".
const activeTo = computed(() => {
  let best = '', length = -1
  for (const item of shownSections.value.flatMap(section => section.items)) {
    for (const target of [item.to, ...item.also]) if (matches(target) && target.length > length) { best = item.to; length = target.length }
  }
  return best
})
function isActive(target: string) { return activeTo.value === target }
/** "Meine Dienste" also belongs to staff who are asked for a service without an own member record. */
function ownVisible(own: NonNullable<NavItem['own']>): boolean {
  if (own === 'duties') return !!auth.linkedPerson?.member || duties.duties.length > 0
  return !!auth.linkedPerson?.[own]
}

function countSentence(to: string): string {
  if (to === '/eingang' && inbox.counts.total > 0) return `, ${inbox.counts.total} offen`
  if (to === '/ich/dienste' && duties.openCount > 0) return `, ${openAnswersText(duties.openCount)}`
  if (to === '/portal-verwaltung' && requestCount.value > 0) {
    return `, ${requestCount.value} ${requestCount.value === 1 ? 'offener Antrag' : 'offene Anträge'}`
  }
  return ''
}
</script>
<style scoped>
.module-navigation { padding: var(--jf-space-2) var(--jf-space-1-5); }
.nav-search { display: flex; align-items: center; gap: var(--jf-space-1); min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1-5); border: 1px solid var(--p-form-field-border-color); border-radius: var(--jf-radius-md); background: var(--p-form-field-background); color: var(--jf-color-text-muted); margin-bottom: var(--jf-space-3); }
.nav-search input { background: transparent; border: 0; color: var(--jf-color-text); width: 100%; min-width: 0; font: inherit; font-size: var(--jf-text-sm); }
.nav-search input::placeholder { color: var(--p-form-field-placeholder-color); }
.nav-search:focus-within { outline: var(--jf-focus-ring); outline-offset: 2px; }
.nav-search input:focus { outline: 0; }
.nav-section + .nav-section { margin-top: var(--jf-space-3); }
h2 { margin: 0 var(--jf-space-1-5) var(--jf-space-1); color: var(--jf-color-text-muted); text-transform: uppercase; font-size: var(--jf-text-xs); letter-spacing: 0.08em; font-weight: var(--jf-weight-bold); }
.nav-link { position: relative; display: flex; align-items: center; gap: var(--jf-space-1-5); min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1-5); border-radius: var(--jf-radius-md); text-decoration: none; color: var(--jf-color-text); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-medium); transition: background-color var(--jf-duration); }
.nav-link + .nav-link { margin-top: 2px; }
.nav-link i { width: 18px; text-align: center; color: var(--jf-color-text-muted); }
.nav-link:hover { background: var(--surface-hover); }
.nav-link.active { background: var(--jf-color-selected); color: var(--jf-color-selected-text); font-weight: var(--jf-weight-semibold); }
.nav-link.active::before { content: ''; position: absolute; left: 0; top: 10px; bottom: 10px; width: 3px; border-radius: 0 3px 3px 0; background: var(--jf-color-primary); }
.nav-link.active i { color: var(--jf-color-primary); }
.nav-link:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.nav-badge { margin-left: auto; min-width: 22px; height: 22px; padding: 0 6px; border-radius: 11px; display: inline-flex; align-items: center; justify-content: center; background: var(--jf-color-primary); color: var(--jf-color-on-primary); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
.nav-empty { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); padding: var(--jf-space-1); }
</style>
