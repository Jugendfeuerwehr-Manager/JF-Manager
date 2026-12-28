<template>
  <nav class="bottom-bar" aria-label="Schnellzugriff">
    <router-link v-for="entry in entries" :key="entry.to" :to="entry.to" class="entry" :class="{ 'entry--active': !menuOpen && entry.active }" :aria-current="entry.active ? 'page' : undefined" @click="emit('navigate')">
      <i :class="entry.icon" aria-hidden="true"></i><span class="entry__label">{{ entry.label }}<span v-if="countOf(entry.to).value" class="sr-only">{{ countOf(entry.to).text }}</span></span>
      <b v-if="countOf(entry.to).value" class="badge" aria-hidden="true">{{ countOf(entry.to).value }}</b>
    </router-link>
    <button type="button" class="entry" aria-haspopup="dialog" @click="emit('search')"><i class="pi pi-search" aria-hidden="true"></i><span class="entry__label">Suche</span></button>
    <button type="button" class="entry" :class="{ 'entry--active': menuOpen || elsewhere }" aria-controls="mobile-menu" :aria-expanded="menuOpen" @click="emit('menu')"><i class="pi pi-bars" aria-hidden="true"></i><span class="entry__label">Menü</span></button>
  </nav>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useModuleNavigation } from '@/composables/useModuleNavigation'
import { useNavigationCounts } from '@/composables/useNavigationCounts'
import { useQuickModule } from '@/composables/useQuickModule'

/** Always visible on phones; the module in the middle is the choice of the account. */
defineProps<{ menuOpen: boolean }>()
const emit = defineEmits<{ navigate: []; search: []; menu: [] }>()
const { activeItem } = useModuleNavigation()
const { quickItem } = useQuickModule()
const { countOf } = useNavigationCounts()

const entries = computed(() => [
  { label: 'Start', icon: 'pi pi-home', to: '/' },
  { label: 'Eingang', icon: 'pi pi-inbox', to: '/eingang' },
  ...(quickItem.value ? [{ label: quickItem.value.label, icon: quickItem.value.icon, to: quickItem.value.to }] : []),
].map(entry => ({ ...entry, active: entry.to === activeItem.value?.to })))
/** Pages that are not in the bar were opened from the menu. */
const elsewhere = computed(() => !entries.value.some(entry => entry.active))
</script>

<style scoped>
.bottom-bar { view-transition-name: app-bottom-nav; position: fixed; inset: auto 0 0; z-index: 1000; display: flex; justify-content: space-around; padding: var(--jf-space-0-5) var(--jf-space-0-5) calc(var(--jf-space-0-5) + env(safe-area-inset-bottom, 0px)); border-top: 1px solid var(--jf-color-border); background: var(--jf-color-card); }
.entry { position: relative; display: flex; flex: 1 1 0; flex-direction: column; align-items: center; justify-content: center; gap: var(--jf-space-0-5); min-width: 0; min-height: 52px; padding: 0; border: 0; border-radius: var(--jf-radius-md); background: transparent; color: var(--jf-color-text-muted); font: inherit; font-size: var(--jf-text-xs); font-weight: var(--jf-weight-medium); text-decoration: none; cursor: pointer; }
.entry i { padding: 2px var(--jf-space-2); border-radius: 999px; font-size: 1.25rem; }
.entry__label { max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.entry--active { color: var(--jf-color-primary); font-weight: var(--jf-weight-bold); }
.entry--active i { background: var(--jf-color-selected); }
.entry:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.badge { position: absolute; top: 4px; left: calc(50% + 6px); min-width: 18px; height: 18px; padding: 0 4px; border-radius: 9px; display: inline-flex; align-items: center; justify-content: center; background: var(--jf-color-primary); color: var(--jf-color-on-primary); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
</style>
