<template>
  <nav v-if="tabs.length > 1" class="area-tabs" :aria-label="`Seiten in ${activeItem?.label}`">
    <router-link v-for="tab in tabs" :key="tab.to" :to="tab.to" class="area-tab" :aria-current="isActive(tab.to) ? 'page' : undefined">{{ tab.label }}</router-link>
  </nav>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useModuleNavigation } from '@/composables/useModuleNavigation'

/** Pages that share one entry of the navigation, e.g. Vorlagen: Formulare and Textbausteine. */
const route = useRoute()
const { activeItem } = useModuleNavigation()
const tabs = computed(() => activeItem.value?.tabs ?? [])

function isActive(to: string) { return route.path === to || route.path.startsWith(`${to}/`) }
</script>

<style scoped>
.area-tabs { display: flex; flex-wrap: wrap; gap: 2px; align-self: flex-start; padding: 3px; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); background: var(--jf-color-card); }
.area-tab { display: inline-flex; align-items: center; min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1-5); border-radius: var(--jf-radius-sm); color: var(--jf-color-text); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-medium); text-decoration: none; }
.area-tab:hover { background: var(--surface-hover); }
.area-tab[aria-current] { background: var(--jf-color-selected); color: var(--jf-color-selected-text); font-weight: var(--jf-weight-semibold); }
.area-tab:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
</style>
