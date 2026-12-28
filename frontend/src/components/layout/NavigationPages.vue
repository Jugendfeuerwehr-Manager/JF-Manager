<template>
  <div>
    <router-link
      v-for="item in items"
      :key="item.to"
      :to="item.to"
      class="page"
      :class="{ 'page--active': item.to === active?.to }"
      :aria-current="item.to === active?.to ? 'page' : undefined"
      @click="emit('navigate')"
    >
      <span class="page__label">{{ item.pageLabel ?? item.label }}<span v-if="countOf(item.to).value" class="sr-only">{{ countOf(item.to).text }}</span></span>
      <span v-if="countOf(item.to).value" class="nav-badge" aria-hidden="true">{{ countOf(item.to).value }}</span>
    </router-link>
  </div>
</template>

<script setup lang="ts">
import type { NavItem } from '@/composables/useModuleNavigation'
import { useNavigationCounts } from '@/composables/useNavigationCounts'

/** The pages of one area, below its entry or in the menu beside the bar. */
defineProps<{ items: NavItem[]; active: NavItem | null }>()
const emit = defineEmits<{ navigate: [] }>()
const { countOf } = useNavigationCounts()
</script>

<style scoped>
.page { display: flex; align-items: center; gap: var(--jf-space-1); min-height: 36px; padding: 0 var(--jf-space-1-5); border-radius: var(--jf-radius-md); color: var(--jf-color-text); font-size: var(--jf-text-sm); text-decoration: none; transition: background-color var(--jf-duration); }
.page:hover { background: var(--surface-hover); }
.page--active { background: var(--jf-color-selected); color: var(--jf-color-selected-text); font-weight: var(--jf-weight-semibold); }
.page:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.page__label { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.nav-badge { flex: none; margin-left: auto; min-width: 22px; height: 22px; padding: 0 6px; border-radius: 11px; display: inline-flex; align-items: center; justify-content: center; background: var(--jf-color-primary); color: var(--jf-color-on-primary); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
@media (pointer: coarse) { .page { min-height: var(--jf-touch-target); } }
</style>
