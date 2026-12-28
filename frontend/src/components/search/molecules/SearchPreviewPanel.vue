<template>
  <section class="search-preview" aria-label="Vorschau">
    <header>
      <span class="preview-kind">{{ preview?.label ?? '' }}</span>
      <h3>{{ result.title }}</h3>
      <span v-if="result.subtitle" class="preview-subtitle">{{ result.subtitle }}</span>
      <span v-for="department in result.departments" :key="department.id ?? 'none'" class="preview-subtitle">{{ department.name }}</span>
    </header>
    <div class="preview-actions">
      <Button :label="openLabel" icon="pi pi-arrow-right" @click="$emit('open', result.to)" />
      <template v-for="step in preview?.actions ?? []" :key="step.key">
        <Button v-if="step.to" :label="step.label" :icon="step.icon" severity="secondary" outlined @click="$emit('open', step.to)" />
        <Button v-else-if="step.href" as="a" :href="step.href" :label="step.label" :icon="step.icon" severity="secondary" outlined />
      </template>
    </div>
    <dl v-if="preview?.facts.length">
      <div v-for="fact in preview.facts" :key="fact.label"><dt>{{ fact.label }}</dt><dd>{{ fact.value }}</dd></div>
    </dl>
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import Button from 'primevue/button'
import type { SearchPreview, SearchResult } from '@/types/search'

const props = defineProps<{ result: SearchResult; preview: SearchPreview | null }>()
defineEmits<{ open: [to: string] }>()

const openLabel = computed(() => (props.result.open_in ? `In „${props.result.open_in.name}“ öffnen` : 'Öffnen'))
</script>

<style scoped>
.search-preview { display: flex; flex-direction: column; gap: var(--jf-space-2); }
header { display: flex; flex-direction: column; gap: 2px; }
h3 { margin: 0; font-size: var(--jf-text-lg); line-height: var(--jf-leading-tight); overflow-wrap: anywhere; }
.preview-kind { min-height: 1.2em; color: var(--jf-color-text-muted); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); }
.preview-subtitle { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.preview-actions { display: flex; flex-direction: column; gap: var(--jf-space-1); }
.preview-actions > * { min-height: var(--jf-touch-target); justify-content: flex-start; text-align: left; text-decoration: none; }
.preview-actions :deep(.p-button-label) { flex: 1; text-align: left; }
dl { display: flex; flex-direction: column; gap: var(--jf-space-1-5); margin: 0; }
dt { color: var(--jf-color-text-muted); font-size: var(--jf-text-xs); }
dd { margin: 0; overflow-wrap: anywhere; white-space: pre-line; }
</style>
