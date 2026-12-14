<template>
  <PageSection :title="title" :description="description" class="settings-category-card">
    <slot></slot>
    <template v-if="$slots.footer" #footer>
      <slot name="footer"></slot>
    </template>
  </PageSection>
</template>

<script setup lang="ts">
import PageSection from '@/components/layout/PageSection.vue'

/** A block of settings; the same card as every other page section. */
interface Props {
  title: string
  description: string
  /** Kept for callers; the section title already names the block. */
  icon?: string
}

defineProps<Props>()
</script>
