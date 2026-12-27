<template>
  <button v-if="menu" type="button" class="area-line area-line--button" :aria-label="`Bereich ${area.label}, im Menü zeigen`" @click="emit('open')">
    <i :class="area.icon" aria-hidden="true"></i>{{ area.label }}<i class="pi pi-angle-down" aria-hidden="true"></i>
  </button>
  <p v-else class="area-line">{{ area.label }}</p>
</template>

<script setup lang="ts">
import type { NavArea } from '@/composables/useModuleNavigation'

/** Says above the page title in which area the page lies; on phones it opens the menu there. */
defineProps<{ area: NavArea; menu: boolean }>()
const emit = defineEmits<{ open: [] }>()
</script>

<style scoped>
.area-line { margin: 0 0 2px; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.area-line--button { display: inline-flex; align-items: center; gap: var(--jf-space-1); min-height: var(--jf-touch-target); margin: calc(-1 * var(--jf-space-1)) 0 0; padding: 0 var(--jf-space-1) 0 0; border: 0; border-radius: var(--jf-radius-md); background: transparent; color: var(--jf-color-selected-text); font: inherit; font-size: 0.9375rem; font-weight: var(--jf-weight-semibold); cursor: pointer; }
.area-line--button:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
@media print { .area-line { display: none; } }
</style>
