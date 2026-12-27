<template>
  <nav class="settings-navigation" aria-label="Einstellungen">
    <button type="button" class="modules" @click="emit('modules')">
      <i class="pi pi-arrow-left" aria-hidden="true"></i><span>Alle Bereiche</span>
    </button>
    <router-link to="/settings" class="home" :aria-current="pageId ? undefined : 'page'">
      <i class="pi pi-cog" aria-hidden="true"></i><span>Einstellungen</span>
    </router-link>
    <section v-for="entry in settings.navGroups" :key="entry.label" class="group">
      <h2>{{ entry.label }}</h2>
      <router-link
        v-for="item in entry.topics"
        :key="item.key"
        :to="item.to"
        class="link"
        :class="{ active: item.key === topic?.key }"
        :aria-current="item.key === topic?.key ? 'page' : undefined"
      >
        <i :class="item.icon" aria-hidden="true"></i><span>{{ item.title }}</span>
      </router-link>
    </section>
  </nav>
</template>

<script setup lang="ts">
import { useSettingsPage } from '@/composables/useSettingsPage'
import { useSettingsStore } from '@/stores/settings'

/** Takes the place of the module navigation while the settings are open (desktop). */
const emit = defineEmits<{ modules: [] }>()
const settings = useSettingsStore()
const { pageId, topic } = useSettingsPage()
</script>

<style scoped>
.settings-navigation { padding: var(--jf-space-2) var(--jf-space-1-5); }
.modules, .home, .link { position: relative; display: flex; align-items: center; gap: var(--jf-space-1-5); width: 100%; min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1-5); border: 0; border-radius: var(--jf-radius-md); background: transparent; color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-medium); text-align: left; text-decoration: none; cursor: pointer; transition: background-color var(--jf-duration); }
.modules { color: var(--jf-color-text-muted); }
.home { margin-bottom: var(--jf-space-2); font-size: var(--jf-text-md); font-weight: var(--jf-weight-bold); }
.group + .group { margin-top: var(--jf-space-2); }
h2 { margin: 0 var(--jf-space-1-5) var(--jf-space-0-5); color: var(--jf-color-text-muted); text-transform: uppercase; font-size: var(--jf-text-xs); letter-spacing: 0.08em; font-weight: var(--jf-weight-bold); }
i { width: 18px; text-align: center; color: var(--jf-color-text-muted); }
.modules:hover, .home:hover, .link:hover { background: var(--surface-hover); }
.link.active, .home[aria-current] { background: var(--jf-color-selected); color: var(--jf-color-selected-text); font-weight: var(--jf-weight-semibold); }
.link.active::before { content: ''; position: absolute; left: 0; top: 10px; bottom: 10px; width: 3px; border-radius: 0 3px 3px 0; background: var(--jf-color-primary); }
.link.active i, .home[aria-current] i { color: var(--jf-color-primary); }
.modules:focus-visible, .home:focus-visible, .link:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
</style>
