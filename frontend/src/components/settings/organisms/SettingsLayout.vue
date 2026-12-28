<template>
  <AppPage class="settings-layout">
    <template v-if="!ownHeader">
      <OverviewHeader
        v-if="topic"
        :eyebrow="isMobile ? undefined : group?.label"
        :title="topic.title"
        :subtitle="topic.description"
        :back-to="isMobile ? '/settings' : undefined"
        back-label="Einstellungen"
      />
      <OverviewHeader v-else title="Einstellungen" subtitle="Zugang, Organisation, Arbeitsbereiche und Betrieb" />

      <nav v-if="topic && topic.pages.length > 1" ref="tabs" class="settings-tabs" :aria-label="`Seiten in ${topic.title}`">
        <router-link
          v-for="item in topic.pages"
          :key="item.id"
          :to="`/settings/${item.id}`"
          class="settings-tabs__link"
          :class="{ 'settings-tabs__link--active': item.id === pageId }"
          :aria-current="item.id === pageId ? 'page' : undefined"
        >{{ item.title }}</router-link>
      </nav>
    </template>

    <StateView
      v-if="settingsStore.error && !settingsStore.hasPermissions"
      kind="error"
      title="Einstellungen konnten nicht geladen werden"
      :message="settingsStore.error"
      @retry="load"
    />
    <StateView v-else-if="!loaded" kind="loading" title="Einstellungen werden geladen …" />
    <StateView v-else-if="pageId && !page" kind="forbidden" message="Du hast keine Berechtigung für diese Einstellungen." />
    <div v-else class="settings-layout__content" :class="{ 'settings-layout__content--form': !ownHeader && pageId }">
      <router-view />
      <SettingsSaveBar
        :visible="forms.dirty.value"
        :title="forms.title.value"
        :items="forms.items.value"
        :saving="forms.saving.value"
        :disabled="forms.blocked.value"
        @save="forms.saveAll()"
        @discard="forms.resetAll()"
      />
    </div>
  </AppPage>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { onBeforeRouteLeave, onBeforeRouteUpdate, useRoute, useRouter, type RouteLocationNormalized } from 'vue-router'
import { useConfirm } from 'primevue/useconfirm'
import { useToast } from 'primevue/usetoast'
import AppPage from '@/components/layout/AppPage.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import StateView from '@/components/common/StateView.vue'
import SettingsSaveBar from '@/components/settings/molecules/SettingsSaveBar.vue'
import { useMobile } from '@/composables/useMobile'
import { useSettingsForms } from '@/composables/useSettingsForms'
import { useSettingsPage } from '@/composables/useSettingsPage'
import { useSettingsStore } from '@/stores/settings'
import { getApiErrorMessage } from '@/utils/apiError'

const settingsStore = useSettingsStore()
const toast = useToast()
const confirm = useConfirm()
const router = useRouter()
const route = useRoute()
const forms = useSettingsForms()
const { pageId, group, topic, page } = useSettingsPage()
// Same breakpoint as the app shell: below it the navigation is a drawer.
const { isMobile } = useMobile(1024)

const loaded = ref(false)
const tabs = ref<HTMLElement | null>(null)
/** On phones the open tab may lie outside the row. */
watch([pageId, tabs], async () => {
  await nextTick()
  const active = tabs.value?.querySelector<HTMLElement>('[aria-current]')
  if (tabs.value && active) tabs.value.scrollLeft = active.offsetLeft - (tabs.value.clientWidth - active.offsetWidth) / 2
})
/** People, roles and departments show the open entry in their own header. */
const ownHeader = computed(() => Boolean(route.meta.ownHeader) && loaded.value)

async function load() {
  try {
    await settingsStore.fetchPermissions()
    // People, roles and departments do not need the settings themselves.
    if (route.meta.ownHeader) loaded.value = true
    // Planners and accounts with only their own rights have no settings to load.
    if (settingsStore.hasSettingsRight) await settingsStore.fetchAllSettings()
  } catch (err) {
    toast.add({ severity: 'error', summary: 'Fehler', detail: getApiErrorMessage(err, 'Fehler beim Laden der Einstellungen'), life: 8000 })
  } finally {
    loaded.value = settingsStore.hasPermissions
  }
  openOnlyTopic()
}

/** An overview with a single entry would be a detour. */
function openOnlyTopic() {
  if (pageId.value) return
  const topics = settingsStore.navGroups.flatMap(entry => entry.topics)
  if (topics.length === 1 && topics[0]) void router.replace(topics[0].to)
}

function mayLeave(to: RouteLocationNormalized, from: RouteLocationNormalized): boolean | Promise<boolean> {
  // Tabs and filters of the same page live in the query and keep the form.
  if (!forms.dirty.value || to.path === from.path) return true
  return new Promise((resolve) => {
    confirm.require({
      header: 'Änderungen verwerfen?',
      message: 'Die ungespeicherten Änderungen auf dieser Seite gehen verloren.',
      icon: 'pi pi-exclamation-triangle',
      acceptLabel: 'Verwerfen',
      rejectLabel: 'Weiter bearbeiten',
      rejectProps: { severity: 'secondary', outlined: true },
      accept: () => { forms.resetAll(); resolve(true) },
      reject: () => resolve(false),
      onHide: () => resolve(false),
    })
  })
}

function warnBeforeUnload(event: BeforeUnloadEvent) {
  if (forms.dirty.value) event.preventDefault()
}

onBeforeRouteLeave(mayLeave)
onBeforeRouteUpdate(mayLeave)
onMounted(() => {
  window.addEventListener('beforeunload', warnBeforeUnload)
  void load()
})
onBeforeUnmount(() => window.removeEventListener('beforeunload', warnBeforeUnload))
</script>

<style scoped>
.settings-layout__content { min-width: 0; display: flex; flex-direction: column; gap: var(--jf-space-3); }
/* Long lines between a name and its switch are hard to follow. */
.settings-layout__content--form { width: 100%; max-width: 68rem; }

/* Pages with tabs of their own (privacy, mail templates): the tabs stand on the page, the panel is a card. */
.settings-layout__content :deep(.p-tablist), .settings-layout__content :deep(.p-tablist-tab-list), .settings-layout__content :deep(.p-tablist-content) { background: transparent; }
.settings-layout__content :deep(.p-tabpanels) { margin-top: var(--jf-space-2); padding: var(--jf-space-2) var(--jf-space-3); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); box-shadow: var(--jf-shadow-sm); }
.settings-layout__content :deep(:is(a:not([class]), a[class=''])) { color: var(--jf-color-primary); }

.settings-tabs { position: relative; display: flex; gap: var(--jf-space-0-5); overflow-x: auto; scrollbar-width: none; border-bottom: 1px solid var(--jf-color-border); }
.settings-tabs__link { display: inline-flex; align-items: center; flex-shrink: 0; min-height: var(--jf-touch-target); padding: 0 var(--jf-space-2); border-bottom: 3px solid transparent; color: var(--jf-color-text-muted); font-weight: var(--jf-weight-semibold); text-decoration: none; }
.settings-tabs__link:hover { color: var(--jf-color-text); }
.settings-tabs__link--active { border-bottom-color: var(--jf-color-primary); color: var(--jf-color-primary); }
.settings-tabs__link:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
</style>
