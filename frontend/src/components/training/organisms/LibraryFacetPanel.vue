<template>
  <aside class="facets" aria-label="Filter">
    <fieldset class="facets__group">
      <legend>Dauer</legend>
      <div v-for="(label, key) in DURATION_LABELS" :key="key" class="facets__option">
        <Checkbox v-model="duration" :value="key" :input-id="`facet-duration-${key}`" />
        <label :for="`facet-duration-${key}`">{{ label }}</label>
        <span class="facets__count">{{ facets?.duration[key] ?? '' }}</span>
      </div>
    </fieldset>

    <fieldset v-if="tagOptions.length" class="facets__group">
      <legend>Tags</legend>
      <div v-for="tag in visibleTags" :key="tag.id" class="facets__option">
        <Checkbox v-model="tags" :value="tag.id" :input-id="`facet-tag-${tag.id}`" />
        <label :for="`facet-tag-${tag.id}`">{{ tag.name }}</label>
        <span class="facets__count">{{ tag.count }}</span>
      </div>
      <Button
        v-if="tagOptions.length > TAG_PREVIEW"
        :label="showAllTags ? 'Weniger Tags zeigen' : `Alle ${tagOptions.length} Tags zeigen`"
        text
        size="small"
        class="facets__more"
        @click="showAllTags = !showAllTags"
      />
    </fieldset>

    <fieldset class="facets__group">
      <legend>Verwendung</legend>
      <div v-for="(label, key) in USAGE_LABELS" :key="key" class="facets__option">
        <Checkbox v-model="usage" :value="key" :input-id="`facet-usage-${key}`" />
        <label :for="`facet-usage-${key}`">{{ label }}</label>
        <span class="facets__count">{{ facets?.usage[key] ?? '' }}</span>
      </div>
    </fieldset>

    <fieldset class="facets__group">
      <legend>Herkunft</legend>
      <div v-for="(label, key) in ORIGIN_LABELS" :key="key" class="facets__option">
        <Checkbox v-model="origin" :value="key" :input-id="`facet-origin-${key}`" />
        <label :for="`facet-origin-${key}`">{{ label }}</label>
        <span class="facets__count">{{ facets?.origin[key] ?? '' }}</span>
      </div>
    </fieldset>
  </aside>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import { DURATION_LABELS, ORIGIN_LABELS, USAGE_LABELS } from '@/composables/useLibraryQuery'
import type {
  LibraryBlockTag,
  LibraryDurationBucket,
  LibraryFacets,
  LibraryOriginFilter,
  LibraryUsageFilter,
} from '@/types/training'

const TAG_PREVIEW = 8

const props = defineProps<{ facets: LibraryFacets | null; allTags: LibraryBlockTag[] }>()
const tags = defineModel<number[]>('tags', { required: true })
const duration = defineModel<LibraryDurationBucket[]>('duration', { required: true })
const usage = defineModel<LibraryUsageFilter[]>('usage', { required: true })
const origin = defineModel<LibraryOriginFilter[]>('origin', { required: true })

const showAllTags = ref(false)

// Tags with hits first; selected tags always stay visible so they can be cleared.
const tagOptions = computed(() =>
  props.allTags
    .map((tag) => ({ ...tag, count: props.facets?.tags[tag.id] ?? 0 }))
    .filter((tag) => tag.count > 0 || tags.value.includes(tag.id))
    .sort((a, b) => b.count - a.count || a.name.localeCompare(b.name, 'de')),
)
const visibleTags = computed(() => {
  if (showAllTags.value) return tagOptions.value
  const preview = tagOptions.value.slice(0, TAG_PREVIEW)
  const hidden = tagOptions.value.slice(TAG_PREVIEW).filter((tag) => tags.value.includes(tag.id))
  return [...preview, ...hidden]
})
</script>

<style scoped>
.facets {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-3);
  padding: var(--jf-space-2);
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-lg);
  background: var(--jf-color-card);
}
.facets__group { display: flex; flex-direction: column; gap: var(--jf-space-0-5); margin: 0; padding: 0; border: 0; min-width: 0; }
.facets__group legend {
  margin-bottom: var(--jf-space-1);
  padding: 0;
  font-size: var(--jf-text-xs);
  font-weight: var(--jf-weight-semibold);
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--jf-color-text-muted);
}
.facets__option { display: flex; align-items: center; gap: var(--jf-space-1); min-height: 2.25rem; }
.facets__option label { flex: 1; cursor: pointer; }
.facets__count { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); font-variant-numeric: tabular-nums; }
.facets__more { align-self: flex-start; }
</style>
