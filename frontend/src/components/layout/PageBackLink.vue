<template>
  <router-link :to="to" class="page-back-link">
    <i class="pi pi-arrow-left" aria-hidden="true"></i>{{ label }}
  </router-link>
</template>

<script setup lang="ts">
import type { RouteLocationRaw } from 'vue-router'

/** The one way back from a detail or form page to its parent page (used by OverviewHeader, too). */
withDefaults(defineProps<{ to: RouteLocationRaw; label?: string }>(), { label: 'Zurück' })
</script>

<style scoped>
.page-back-link {
  display: inline-flex;
  align-items: center;
  gap: var(--jf-space-0-5);
  min-height: 1.75rem;
  font-size: var(--jf-text-xs);
  font-weight: var(--jf-weight-bold);
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--jf-color-primary);
  text-decoration: none;
}

.page-back-link:hover {
  text-decoration: underline;
}

.page-back-link i {
  font-size: 0.7rem;
}

@media (pointer: coarse) {
  .page-back-link {
    min-height: var(--jf-touch-target);
  }
}
</style>
