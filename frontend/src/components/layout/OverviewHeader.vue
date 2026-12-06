<template>
  <header class="overview-header">
    <div v-if="$slots.leading" class="overview-header__leading"><slot name="leading" /></div>
    <div class="overview-header__info">
      <p v-if="backTo || eyebrow" class="overview-header__eyebrow">
        <PageBackLink v-if="backTo" :to="backTo" :label="backLabel" />
        <span v-if="backTo && eyebrow" aria-hidden="true">·</span>
        <span v-if="eyebrow">{{ eyebrow }}</span>
      </p>
      <div class="overview-header__title-row">
        <h1 class="overview-header__title">{{ title }}</h1>
        <slot name="badge" />
      </div>
      <p v-if="subtitle || $slots.subtitle" class="overview-header__subtitle"><slot name="subtitle">{{ subtitle }}</slot></p>
      <div v-if="$slots.meta" class="overview-header__meta">
        <slot name="meta" />
      </div>
    </div>
    <div v-if="$slots.actions" class="overview-header__actions">
      <slot name="actions" />
    </div>
  </header>
</template>

<script setup lang="ts">
import type { RouteLocationRaw } from 'vue-router'
import PageBackLink from './PageBackLink.vue'

/**
 * The one page header of the app: overview, detail and form pages all use it.
 * Detail and form pages pass `backTo`/`backLabel` instead of their own breadcrumbs
 * or back links, so they line up with the list they came from.
 */
interface Props {
  title: string
  subtitle?: string
  eyebrow?: string
  backTo?: RouteLocationRaw
  backLabel?: string
}

// Slots are checked with $slots in the template: useSlots() inside computed() is not
// reactive, so actions that appear after loading (v-if on the slot) never showed up.
withDefaults(defineProps<Props>(), { backLabel: 'Zurück' })
</script>

<style scoped>
.overview-header {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: var(--jf-space-2) var(--jf-space-3);
}

.overview-header__info {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-0-5);
}

.overview-header__eyebrow {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0 var(--jf-space-1);
  margin: 0;
  font-size: var(--jf-text-xs);
  font-weight: var(--jf-weight-bold);
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--jf-color-text-muted);
}

.overview-header__leading {
  flex-shrink: 0;
  align-self: center;
}

.overview-header__title-row {
  display: flex;
  align-items: center;
  gap: var(--jf-space-1-5);
  flex-wrap: wrap;
  min-width: 0;
}

.overview-header__title {
  margin: 0;
  min-width: 0;
  overflow-wrap: anywhere;
  font-size: clamp(var(--jf-text-xl), 1.2rem + 1vw, var(--jf-text-2xl));
  line-height: var(--jf-leading-tight);
  font-weight: var(--jf-weight-bold);
  letter-spacing: -0.015em;
  color: var(--jf-color-text);
}

.overview-header__subtitle {
  margin: 0;
  color: var(--jf-color-text-muted);
  font-size: var(--jf-text-md);
}

.overview-header__meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--jf-space-1);
  margin-top: var(--jf-space-0-5);
  font-size: var(--jf-text-sm);
  color: var(--jf-color-text-muted);
}

.overview-header__actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  align-items: center;
  gap: var(--jf-space-1);
}

@media (max-width: 768px) {
  .overview-header {
    flex-wrap: wrap;
    align-items: center;
  }

  .overview-header__info {
    flex-basis: 0;
  }

  .overview-header__actions {
    flex-basis: 100%;
    justify-content: flex-start;
  }
}
</style>
