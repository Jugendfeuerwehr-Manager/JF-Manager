<template>
  <AppPage class="settings-layout">
    <OverviewHeader
      v-if="activeItem"
      :eyebrow="isMobile ? undefined : 'Einstellungen'"
      :title="activeItem.title"
      :subtitle="activeItem.description"
      :back-to="isMobile ? '/settings' : undefined"
      back-label="Einstellungen"
    />
    <OverviewHeader v-else title="Einstellungen" subtitle="Anwendung, Kommunikation, Sicherheit und Betrieb einrichten" />

    <StateView v-if="settingsStore.loading && !settingsStore.canViewAnySettings" kind="loading" title="Einstellungen werden geladen …" />
    <StateView
      v-else-if="settingsStore.error && !settingsStore.canViewAnySettings"
      kind="error"
      title="Einstellungen konnten nicht geladen werden"
      :message="settingsStore.error"
      @retry="load"
    />
    <StateView
      v-else-if="!settingsStore.canViewAnySettings"
      kind="forbidden"
      message="Du hast keine Berechtigung, Einstellungen anzuzeigen."
    />

    <div v-else class="settings-layout__body">
      <nav v-if="!isMobile" class="settings-nav" aria-label="Einstellungsbereiche">
        <section v-for="group in settingsStore.navGroups" :key="group.label" class="settings-nav__group">
          <h2 class="settings-nav__label">{{ group.label }}</h2>
          <router-link
            v-for="item in group.items"
            :key="item.id"
            :to="`/settings/${item.id}`"
            class="settings-nav__link"
            :class="{ 'settings-nav__link--active': activeSection === item.id }"
            :aria-current="activeSection === item.id ? 'page' : undefined"
          >
            <i :class="item.icon" aria-hidden="true"></i>
            <span>{{ item.title }}</span>
          </router-link>
        </section>
      </nav>

      <div class="settings-layout__content">
        <router-view v-if="!settingsStore.loading || hasLoadedOnce" />
        <StateView v-else kind="loading" title="Einstellungen werden geladen …" />
      </div>
    </div>
  </AppPage>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useToast } from 'primevue/usetoast'
import AppPage from '@/components/layout/AppPage.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import StateView from '@/components/common/StateView.vue'
import { useSettingsStore } from '@/stores/settings'
import { useMobile } from '@/composables/useMobile'

const settingsStore = useSettingsStore()
const toast = useToast()
const router = useRouter()
const route = useRoute()
// Same breakpoint as the app shell: below it the module navigation is a drawer, too.
const { isMobile } = useMobile(1024)

const hasLoadedOnce = ref(false)

/** Route names are 'settings-general', 'settings-email', …; the index has no section. */
const activeSection = computed(() => {
  // Pages below a section name it themselves.
  if (typeof route.meta.settingsSection === 'string') return route.meta.settingsSection
  const name = route.name as string | undefined
  if (!name || name === 'settings-index') return ''
  return name.replace('settings-', '')
})

const activeItem = computed(() => {
  if (!activeSection.value) return null
  return settingsStore.navGroups.flatMap((group) => group.items).find((item) => item.id === activeSection.value) ?? null
})

async function load() {
  try {
    await settingsStore.fetchPermissions()
    // Planners without a settings right only see the cards of their department.
    if (settingsStore.hasSettingsRight) {
      await settingsStore.fetchAllSettings()
    }
    hasLoadedOnce.value = true
    // On desktop the navigation is always visible, so the index opens the first section.
    if (!isMobile.value && route.name === 'settings-index') {
      const firstItem = settingsStore.navGroups[0]?.items[0]
      if (firstItem) router.replace(`/settings/${firstItem.id}`)
    }
  } catch {
    hasLoadedOnce.value = true
    toast.add({
      severity: 'error',
      summary: 'Fehler',
      detail: 'Fehler beim Laden der Einstellungen',
      life: 5000,
    })
  }
}

onMounted(load)
</script>

<style scoped>
.settings-layout__body {
  display: grid;
  grid-template-columns: 15rem minmax(0, 1fr);
  gap: var(--jf-space-4);
  align-items: start;
}

.settings-layout__content {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-3);
}

/* Same look as the module navigation, so the settings feel like part of the app. */
.settings-nav {
  position: sticky;
  top: calc(var(--topbar-height, 64px) + var(--jf-space-3));
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-3);
}

.settings-nav__label {
  margin: 0 var(--jf-space-1-5) var(--jf-space-1);
  color: var(--jf-color-text-muted);
  text-transform: uppercase;
  font-size: var(--jf-text-xs);
  letter-spacing: 0.08em;
  font-weight: var(--jf-weight-bold);
}

.settings-nav__link {
  position: relative;
  display: flex;
  align-items: center;
  gap: var(--jf-space-1-5);
  min-height: 2.5rem;
  padding: 0 var(--jf-space-1-5);
  border-radius: var(--jf-radius-md);
  text-decoration: none;
  color: var(--jf-color-text);
  font-size: var(--jf-text-sm);
  font-weight: var(--jf-weight-medium);
  transition: background-color var(--jf-duration);
}

.settings-nav__link + .settings-nav__link {
  margin-top: 2px;
}

.settings-nav__link i {
  width: 18px;
  text-align: center;
  color: var(--jf-color-text-muted);
}

.settings-nav__link:hover {
  background: var(--p-content-hover-background);
}

.settings-nav__link--active {
  background: var(--jf-color-selected);
  color: var(--jf-color-selected-text);
  font-weight: var(--jf-weight-semibold);
}

.settings-nav__link--active::before {
  content: '';
  position: absolute;
  left: 0;
  top: 8px;
  bottom: 8px;
  width: 3px;
  border-radius: 0 3px 3px 0;
  background: var(--jf-color-primary);
}

.settings-nav__link--active i {
  color: var(--jf-color-primary);
}

.settings-nav__link:focus-visible {
  outline: var(--jf-focus-ring);
  outline-offset: -2px;
}

@media (max-width: 1023px) {
  .settings-layout__body {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
