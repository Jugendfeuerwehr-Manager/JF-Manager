<template>
  <div class="layout-wrapper" :class="{ 'layout-wrapper--nav-hidden': workspaceNavHidden, 'layout-wrapper--nav-narrow': narrow && !showSettingsNavigation }">
    <a href="#main-content" class="skip-link">Zum Inhalt springen</a>
    <AppTopbar v-if="!isMobile" />
    <header v-else class="mobile-toolbar">
      <div class="mobile-context">
        <DepartmentSwitcher compact />
        <router-link v-if="!departmentsStore.departments.length" to="/" class="mobile-title">{{ websiteTitle }}</router-link>
      </div>
      <Button v-if="canScan" icon="pi pi-qrcode" text rounded aria-label="Stück scannen" @click="openScanner" />
      <StaffNotificationBell />
      <Button icon="pi pi-user" text rounded aria-label="Benutzermenü öffnen" aria-haspopup="menu" @click="toggleUserMenu" />
    </header>

    <aside v-if="!isMobile && !workspaceNavHidden" class="desktop-sidebar">
      <SettingsNavigation v-if="showSettingsNavigation" class="settings-sidebar" @modules="showModules = true" />
      <ModuleNavigation v-else @navigate="showModules = false" />
    </aside>
    <main id="main-content" tabindex="-1" class="layout-main" :inert="menuVisible">
      <div class="layout-content" :class="{ 'layout-content--full-width': route.meta.fullWidth, 'layout-content--wide': route.meta.wide }">
        <AreaLine v-if="lineArea" :area="lineArea" :menu="isMobile" @open="menuVisible = true" />
        <router-view :key="pageKey" />
      </div>
    </main>

    <template v-if="isMobile">
      <MobileMenu v-if="menuVisible" @close="closeMenu" @customize="quickDialogVisible = true" />
      <MobileBottomBar :menu-open="menuVisible" @navigate="menuVisible = false" @search="openSearchByTap" @menu="menuVisible = !menuVisible" />
      <QuickModuleDialog v-model:visible="quickDialogVisible" />
    </template>
    <Menu ref="userMenu" :model="userMenuItems" popup />
    <AppConfirmDialog group="session-timeout" />
    <GlobalSearch />
  </div>
</template>
<script setup lang="ts">
import { ref, computed, nextTick, onMounted, onUnmounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useDepartmentsStore } from '@/stores/departments'
import { useInboxStore } from '@/stores/inbox'
import { useAppSettings } from '@/composables/useAppSettings'
import { useTheme } from '@/composables/useTheme'
import AppTopbar from './AppTopbar.vue'
import AreaLine from './AreaLine.vue'
import MobileBottomBar from './MobileBottomBar.vue'
import MobileMenu from './MobileMenu.vue'
import ModuleNavigation from './ModuleNavigation.vue'
import QuickModuleDialog from './QuickModuleDialog.vue'
import SettingsNavigation from '@/components/settings/organisms/SettingsNavigation.vue'
import StaffNotificationBell from '@/components/notifications/StaffNotificationBell.vue'
import Button from 'primevue/button'
import Menu from 'primevue/menu'
import AppConfirmDialog from '@/components/common/AppConfirmDialog.vue'
import { useSessionTimeout } from '@/composables/useSessionTimeout'
import DepartmentSwitcher from '@/components/departments/atoms/DepartmentSwitcher.vue'
import { useDutiesStore } from '@/stores/duties'
import GlobalSearch from '@/components/search/organisms/GlobalSearch.vue'
import { useSearchStore } from '@/stores/search'
import { useSettingsStore } from '@/stores/settings'
import { holdKeyboard } from '@/utils/keepKeyboard'
import { useWorkspaceNavigation } from '@/composables/useWorkspaceNavigation'
import { moduleEnabled } from '@/composables/useClientConfiguration'
import { useModuleNavigation } from '@/composables/useModuleNavigation'
import { useSidebarWidth } from '@/composables/useSidebarWidth'
import { preloadModules } from '@/router/preload'
const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()
const departmentsStore = useDepartmentsStore()
const inbox = useInboxStore()
const duties = useDutiesStore()
const search = useSearchStore()
const settings = useSettingsStore()
/** Another department or record gets a fresh page: detail pages read the id once, when they are created. */
const pageKey = computed(() => `${departmentsStore.activeDepartmentId ?? 'all'}:${route.params.id ?? ''}`)
useSessionTimeout()
const { navHidden } = useWorkspaceNavigation()
const { narrow } = useSidebarWidth()
const { areas, settingsItem, activeItem, activeArea } = useModuleNavigation()
/** Only workspace routes honour the hidden navigation, so it never goes missing elsewhere. */
const workspaceNavHidden = computed(() => navHidden.value && !!route.meta.workspace)
/** In the settings the sidebar lists the settings; "Alle Bereiche" brings the modules back. */
const showModules = ref(false)
const showSettingsNavigation = computed(() =>
  !showModules.value &&
  (route.path === '/settings' || route.path.startsWith('/settings/')) &&
  settings.navGroups.reduce((count, group) => count + group.topics.length, 0) > 1,
)
const { websiteTitle } = useAppSettings()
const { themeMode, setMode } = useTheme()
const userMenu = ref()
const isMobile = ref(window.innerWidth < 1024)
const menuVisible = ref(false)
const quickDialogVisible = ref(false)
/** The area above the title: on phones on every page, on wide screens only where the page is an entry itself. */
const lineArea = computed(() => {
  const area = activeArea.value
  if (!area || area.items.length < 2 || route.meta.fullWidth) return null
  const entry = activeItem.value
  const isEntry = [entry?.to, ...(entry?.also ?? []), ...(entry?.tabs ?? []).map(tab => tab.to)].includes(route.path)
  if (isMobile.value) return area
  // "Mitglieder" above "Mitglieder" says nothing.
  return isEntry && entry?.label !== area.label ? area : null
})
/** The page behind the menu is inert, so the focus goes back to it by hand. */
async function closeMenu() {
  menuVisible.value = false
  await nextTick()
  document.querySelector<HTMLElement>('[aria-controls="mobile-menu"]')?.focus()
}
const userMenuItems = computed(() => [
  { label: 'Mein Profil', icon: 'pi pi-user', command: () => router.push('/profile') },
  { label: 'Farbschema wechseln', icon: themeIcon.value, command: cycleTheme },
  { separator: true },
  { label: 'Abmelden', icon: 'pi pi-sign-out', command: handleLogout },
])
const themeIcon = computed(() => themeMode.value === 'dark' ? 'pi pi-moon' : themeMode.value === 'light' ? 'pi pi-sun' : 'pi pi-desktop')
function cycleTheme() {
  const modes = ['light', 'dark', 'system'] as const
  setMode(modes[(modes.indexOf(themeMode.value) + 1) % modes.length]!)
}
function toggleUserMenu(event: Event) { userMenu.value.toggle(event) }
// Handscanner laufen über die globale Suche; dieser Knopf öffnet die Kamera für Geräte & PSA.
const canScan = computed(() => authStore.hasPerm('equipment.view_asset') && moduleEnabled('equipment'))
function openScanner() { void router.push({ name: 'equipment-find', query: { camera: '1', scan: String(Date.now()) } }) }
function handleLogout() { void authStore.logout() }
function openSearchByTap() { menuVisible.value = false; holdKeyboard(); search.open() }
/** Ctrl/Cmd + K everywhere, except on top of an open dialog (its input would be lost). */
function onSearchShortcut(event: KeyboardEvent) {
  if (event.defaultPrevented || event.altKey || event.shiftKey || !(event.ctrlKey || event.metaKey) || event.key.toLowerCase() !== 'k') return
  event.preventDefault()
  if (search.visible) search.close()
  else if (!document.querySelector('[role="dialog"][aria-modal="true"], [role="alertdialog"]')) search.open()
}
function handleResize() { isMobile.value = window.innerWidth < 1024; if (!isMobile.value) menuVisible.value = false }
watch(() => route.path, () => { menuVisible.value = false; showModules.value = false })
onMounted(() => { window.addEventListener('resize', handleResize); window.addEventListener('keydown', onSearchShortcut); inbox.startPolling(); if (!authStore.mfaSetupRequired) void duties.fetchDuties(); preloadModules(router, [...areas.value.flatMap(area => area.items.map(item => item.to)), settingsItem.value.to]) })
onUnmounted(() => { window.removeEventListener('resize', handleResize); window.removeEventListener('keydown', onSearchShortcut); search.close(); inbox.stopPolling() })
</script>
<style scoped>
.layout-wrapper { --topbar-height: 64px; --sidebar-width: 248px; --mobile-bar-height: 56px; min-height: 100dvh; background: var(--jf-color-ground); }
.skip-link { position: fixed; top: -100px; left: var(--jf-space-2); z-index: 2000; padding: var(--jf-space-1) var(--jf-space-2); border-radius: var(--jf-radius-md); background: var(--jf-color-card); color: var(--jf-color-text); box-shadow: var(--jf-shadow-lg); }
.skip-link:focus { top: var(--jf-space-1); }
.desktop-sidebar { view-transition-name: app-sidebar; position: fixed; top: var(--topbar-height); left: 0; bottom: 0; width: var(--sidebar-width); background: var(--jf-color-card); border-right: 1px solid var(--jf-color-border); z-index: 900; }
.settings-sidebar { height: 100%; overflow-y: auto; }
.layout-main { margin-left: var(--sidebar-width); padding-top: var(--topbar-height); min-width: 0; }
.layout-main:focus { outline: none; }
.layout-wrapper--nav-narrow { --sidebar-width: 68px; }
.layout-wrapper--nav-hidden { --sidebar-width: 0px; }
.layout-content { padding: var(--jf-space-3) var(--jf-space-4) var(--jf-space-6); max-width: var(--jf-page-max-width); margin: 0 auto; }
.layout-content--full-width { max-width: none; padding: 0; }
/* One content width for every page; wide pages (calendar, boards) keep the padding but use large screens fully. */
.layout-content--wide { max-width: none; }
.mobile-toolbar { view-transition-name: app-topbar; position: fixed; inset: 0 0 auto; height: var(--mobile-bar-height); z-index: 1000; background: var(--jf-color-card); border-bottom: 1px solid var(--jf-color-border); display: flex; align-items: center; padding: 0 var(--jf-space-0-5) 0 var(--jf-space-1); gap: var(--jf-space-0-5); }
.mobile-context { flex: 1; min-width: 0; display: flex; }
.mobile-context :deep(.department-switcher) { min-width: 0; max-width: 100%; }
.mobile-title { font-weight: var(--jf-weight-bold); font-size: var(--jf-text-md); color: var(--jf-color-text); text-decoration: none; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
@media (max-width: 1023px) { .layout-main { margin-left: 0; padding-top: var(--mobile-bar-height); padding-bottom: calc(72px + env(safe-area-inset-bottom, 0px)); } .layout-content { padding: var(--jf-space-2); } .layout-content--full-width { padding: 0; } }
@media (max-width: 480px) { .layout-content { padding: var(--jf-space-1-5); } .layout-content--full-width { padding: 0; } }
@media print { .desktop-sidebar, .mobile-toolbar, .layout-wrapper > nav, .skip-link { display: none !important; } .layout-main { margin: 0; padding: 0; } .layout-content { max-width: none; padding: 0; } }
</style>
