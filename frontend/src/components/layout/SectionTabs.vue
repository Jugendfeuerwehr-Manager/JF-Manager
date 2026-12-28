<template>
  <nav v-if="tabs.length > 1" class="area-tabs" :aria-label="label">
    <RouterLink
      v-for="tab in tabs"
      :key="tab.key"
      :to="tab.to"
      class="area-tab"
      :class="{ 'is-active': tab.active }"
      :aria-current="tab.active ? 'page' : undefined"
    >
      <i v-if="tab.icon" :class="tab.icon" aria-hidden="true"></i>{{ tab.label }}
      <span v-if="tab.count" class="area-tab__count">{{ tab.count }}<span class="sr-only"> {{ tab.countLabel || 'offen' }}</span></span>
    </RouterLink>
  </nav>
</template>

<script setup lang="ts">
import { RouterLink, type RouteLocationRaw } from 'vue-router'

/** One row of tabs under an area header; the same look in every area (Geräte & PSA, Einsatzdienst, MPF). */
export interface SectionTab {
  key: string
  label: string
  to: RouteLocationRaw
  active: boolean
  icon?: string
  count?: number
  countLabel?: string
}

defineProps<{ tabs: SectionTab[]; label: string }>()
</script>

<style scoped>
.area-tabs { display: flex; gap: var(--jf-space-0-5); overflow-x: auto; border-bottom: 1px solid var(--jf-color-border); scrollbar-width: thin; }
.area-tab { display: inline-flex; align-items: center; gap: var(--jf-space-1); min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1-5); border-bottom: 2px solid transparent; color: var(--jf-color-text-muted); text-decoration: none; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-medium); white-space: nowrap; }
.area-tab:hover { color: var(--jf-color-text); background: var(--surface-hover); }
.area-tab:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.area-tab.is-active { border-bottom-color: var(--jf-color-primary); color: var(--jf-color-selected-text, var(--jf-color-primary)); font-weight: var(--jf-weight-semibold); }
.area-tab i { font-size: 0.875rem; }
.area-tab__count { min-width: 20px; height: 20px; padding: 0 6px; border-radius: 10px; display: inline-flex; align-items: center; justify-content: center; background: var(--jf-color-warning-surface); color: var(--jf-color-warning); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
</style>
