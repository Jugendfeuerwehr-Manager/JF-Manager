<template>
  <span v-if="moduleEnabled('mpf')" class="mpf-synced" :title="title">
    <i class="pi pi-sync" aria-hidden="true"></i>mit MPF abgeglichen
  </span>
</template>

<script setup lang="ts">
import { moduleEnabled } from '@/composables/useClientConfiguration'

/** The one way a page says that its data is kept in step with MPF; hidden when the MPF connection is switched off. */
withDefaults(defineProps<{ title?: string }>(), {
  title: 'Änderungen hier werden mit MPF abgeglichen – in beide Richtungen.',
})
</script>

<style scoped>
.mpf-synced { display: inline-flex; align-items: center; gap: var(--jf-space-0-5); padding: 2px var(--jf-space-1); border-radius: 999px; background: var(--jf-color-info-surface); color: var(--jf-color-info); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-semibold); white-space: nowrap; }
.mpf-synced i { font-size: 0.75rem; }
</style>
