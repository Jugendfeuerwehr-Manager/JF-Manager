<template>
  <div class="settings-overview">
    <label class="settings-overview__search">
      <i class="pi pi-search" aria-hidden="true"></i>
      <input v-model="query" type="search" placeholder="Einstellung suchen, z. B. Logo oder Erinnerung" aria-label="Einstellungen durchsuchen" />
    </label>

    <section v-if="query.trim()" class="settings-overview__group" aria-live="polite">
      <h2 class="settings-overview__label">{{ hits.length === 1 ? '1 Treffer' : `${hits.length} Treffer` }}</h2>
      <div v-if="hits.length" class="settings-overview__items">
        <router-link v-for="hit in hits" :key="`${hit.to}:${hit.label}`" :to="hit.to" class="settings-overview__item">
          <span class="settings-overview__icon" aria-hidden="true"><i :class="hit.icon" /></span>
          <span class="settings-overview__text">
            <span class="settings-overview__title">{{ hit.label }}</span>
            <span class="settings-overview__description">{{ hit.place }}</span>
          </span>
          <i class="pi pi-chevron-right settings-overview__chevron" aria-hidden="true" />
        </router-link>
      </div>
      <p v-else class="settings-overview__empty">Dazu gibt es keine Einstellung, die du öffnen darfst.</p>
    </section>

    <div v-else class="settings-overview__groups">
      <section v-for="group in settingsStore.navGroups" :key="group.label" class="settings-overview__group">
        <h2 class="settings-overview__label">{{ group.label }}</h2>
        <div class="settings-overview__items">
          <router-link v-for="item in group.topics" :key="item.key" :to="item.to" class="settings-overview__item">
            <span class="settings-overview__icon" aria-hidden="true"><i :class="item.icon" /></span>
            <span class="settings-overview__text">
              <span class="settings-overview__title">{{ item.title }}</span>
              <span class="settings-overview__description">{{ item.description }}</span>
            </span>
            <StatusBadge v-if="item.key === 'people' && withoutRole" severity="warning" :label="`${withoutRole} ohne Rolle`" />
            <i class="pi pi-chevron-right settings-overview__chevron" aria-hidden="true" />
          </router-link>
        </div>
      </section>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import { useAdminStore } from '@/stores/admin'
import { useAuthStore } from '@/stores/auth'
import { useSettingsStore } from '@/stores/settings'
import { searchSettings } from '@/utils/settingsSearch'

/** Start page of the settings; the page header comes from SettingsLayout. */
const settingsStore = useSettingsStore()
const admin = useAdminStore()
const auth = useAuthStore()

const query = ref('')
const hits = computed(() => searchSettings(settingsStore.navGroups, query.value))
/** People who can sign in but have nothing to do yet. */
const withoutRole = computed(() => admin.usersWithoutRole.length)

onMounted(() => {
  if (!auth.hasPerm('users.view_customuser')) return
  // Only a hint next to "Personen"; the overview works without it.
  void admin.fetchAllUsers().catch(() => undefined)
})
</script>

<style scoped>
.settings-overview { display: flex; flex-direction: column; gap: var(--jf-space-3); }
.settings-overview__search { display: flex; align-items: center; gap: var(--jf-space-1); width: 100%; max-width: 34rem; min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1-5); border: 1px solid var(--p-form-field-border-color); border-radius: var(--jf-radius-md); background: var(--p-form-field-background); color: var(--jf-color-text-muted); }
.settings-overview__search:focus-within { outline: var(--jf-focus-ring); outline-offset: 2px; }
.settings-overview__search input { flex: 1; min-width: 0; min-height: 2.5rem; border: 0; outline: 0; background: transparent; color: var(--jf-color-text); font: inherit; }
.settings-overview__groups { display: grid; gap: var(--jf-space-3); align-items: start; }
.settings-overview__group { min-width: 0; }
.settings-overview__label { margin: 0 0 var(--jf-space-1); color: var(--jf-color-text-muted); text-transform: uppercase; font-size: var(--jf-text-xs); letter-spacing: 0.08em; font-weight: var(--jf-weight-bold); }
.settings-overview__items { border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); box-shadow: var(--jf-shadow-sm); overflow: hidden; }
.settings-overview__item { display: flex; align-items: center; gap: var(--jf-space-1-5); min-height: var(--jf-touch-target); padding: var(--jf-space-1-5) var(--jf-space-2); color: var(--jf-color-text); text-decoration: none; transition: background-color var(--jf-duration); }
.settings-overview__item + .settings-overview__item { border-top: 1px solid var(--jf-color-border); }
.settings-overview__item:hover { background: var(--p-content-hover-background); }
.settings-overview__item:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.settings-overview__icon { display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0; width: 2.25rem; height: 2.25rem; border-radius: var(--jf-radius-md); background: var(--jf-color-selected); color: var(--jf-color-primary); }
.settings-overview__text { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.settings-overview__title { font-weight: var(--jf-weight-semibold); }
.settings-overview__description { font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
.settings-overview__chevron { flex-shrink: 0; font-size: 0.75rem; color: var(--jf-color-text-muted); }
.settings-overview__empty { margin: 0; color: var(--jf-color-text-muted); }
@media (min-width: 1100px) {
  /* Columns, not rows: groups of different length leave no holes. */
  .settings-overview__groups { display: block; columns: 2; column-gap: var(--jf-space-3); }
  .settings-overview__groups > .settings-overview__group { break-inside: avoid; padding-bottom: var(--jf-space-3); }
}
</style>
