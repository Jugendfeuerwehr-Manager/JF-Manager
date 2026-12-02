<template>
  <header class="count-head">
    <RouterLink :to="back" class="count-head__back" :aria-label="backLabel">
      <i class="pi pi-chevron-left" aria-hidden="true"></i>
    </RouterLink>
    <div class="count-head__text">
      <span class="count-head__kicker">{{ kicker }}</span>
      <h1 class="count-head__title">{{ title }}</h1>
    </div>
    <span v-if="store.pendingSteps" class="count-head__sync" :class="{ 'count-head__sync--offline': store.offline }" role="status">
      <i :class="store.offline ? 'pi pi-wifi' : 'pi pi-sync'" aria-hidden="true"></i>
      {{ store.offline ? `offline · ${store.pendingSteps} offen` : 'überträgt …' }}
    </span>
    <slot name="actions" />
  </header>
</template>

<script setup lang="ts">
import { RouterLink, type RouteLocationRaw } from 'vue-router'
import { useStocktakingStore } from '@/stores/stocktaking'

interface Props {
  title: string
  kicker?: string
  back: RouteLocationRaw
  backLabel?: string
}
withDefaults(defineProps<Props>(), { kicker: '', backLabel: 'Zurück' })
const store = useStocktakingStore()
</script>

<style scoped>
.count-head {
  display: flex;
  align-items: center;
  gap: var(--jf-space-1);
  padding: var(--jf-space-1) var(--jf-space-1-5) var(--jf-space-1) var(--jf-space-0-5);
  background: var(--jf-color-card);
  border-bottom: 1px solid var(--jf-color-border);
}
.count-head__back {
  width: var(--jf-touch-target);
  height: var(--jf-touch-target);
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--jf-color-text);
  border-radius: var(--jf-radius-md);
}
.count-head__back:focus-visible { outline: var(--jf-focus-ring); }
.count-head__text { flex: 1; min-width: 0; display: flex; flex-direction: column; }
.count-head__kicker { font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
.count-head__title {
  margin: 0;
  font-size: var(--jf-text-lg);
  font-weight: var(--jf-weight-bold);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.count-head__sync {
  font-size: var(--jf-text-xs);
  font-weight: var(--jf-weight-semibold);
  color: var(--jf-color-info);
  background: var(--jf-color-info-surface);
  border-radius: 999px;
  padding: 0.2rem 0.6rem;
  display: inline-flex;
  gap: 0.3rem;
  align-items: center;
  white-space: nowrap;
}
.count-head__sync--offline { color: var(--jf-color-warning); background: var(--jf-color-warning-surface); }
</style>
