<template>
  <section class="page-section" :aria-labelledby="title ? headingId : undefined">
    <header v-if="title || $slots.actions" class="page-section__head">
      <div class="page-section__heading">
        <h2 v-if="title" :id="headingId" class="page-section__title">{{ title }}</h2>
        <p v-if="description" class="page-section__description">{{ description }}</p>
      </div>
      <div v-if="$slots.actions" class="page-section__actions"><slot name="actions" /></div>
    </header>
    <slot />
    <footer v-if="$slots.footer" class="page-section__footer"><slot name="footer" /></footer>
  </section>
</template>

<script setup lang="ts">
import { useId } from 'vue'

/**
 * The standard content card of a page (same look as the member, parent and service forms):
 * card surface, one padding, an optional h2 with description and actions, and a footer for
 * save buttons.
 */
defineProps<{
  title?: string
  description?: string
}>()

const headingId = useId()
</script>

<style scoped>
.page-section {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-2);
  min-width: 0;
  padding: var(--jf-space-3);
  background: var(--jf-color-card);
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-lg);
  box-shadow: var(--jf-shadow-sm);
}

.page-section__head {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--jf-space-1) var(--jf-space-2);
}

.page-section__heading {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.page-section__title {
  margin: 0;
  font-size: var(--jf-text-lg);
  font-weight: var(--jf-weight-semibold);
  line-height: var(--jf-leading-tight);
}

.page-section__description {
  margin: 0;
  font-size: var(--jf-text-sm);
  color: var(--jf-color-text-muted);
}

.page-section__actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--jf-space-1);
}

.page-section__footer {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: var(--jf-space-1);
  padding-top: var(--jf-space-2);
  border-top: 1px solid var(--jf-color-border);
}

@media (max-width: 480px) {
  .page-section {
    padding: var(--jf-space-2);
  }
}
</style>
