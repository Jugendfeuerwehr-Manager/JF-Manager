<template>
  <button type="button" class="library-card" :style="categoryStyle" @click="emit('open', block)">
    <span class="library-card__band">
      <span class="library-card__category">{{ block.category_name ?? 'Ohne Kategorie' }}</span>
      <span class="library-card__duration">
        <i class="pi pi-clock" aria-hidden="true"></i>
        {{ formatDuration(block.default_duration_minutes) }}
      </span>
    </span>
    <span class="library-card__body">
      <span class="library-card__title">{{ block.title }}</span>
      <span v-if="block.description" class="library-card__description">{{ block.description }}</span>
      <span v-if="block.tags.length" class="library-card__tags">
        <span v-for="tag in block.tags" :key="tag.id" class="library-card__tag">{{ tag.name }}</span>
      </span>
    </span>
    <span class="library-card__footer">
      <span><i class="pi pi-calendar" aria-hidden="true"></i> {{ usageLabel(block) }}</span>
      <span v-if="block.material_count">
        <i class="pi pi-box" aria-hidden="true"></i> {{ countLabel(block.material_count, 'Material', 'Materialien') }}
      </span>
      <span v-if="block.media_count">
        <i class="pi pi-image" aria-hidden="true"></i> {{ countLabel(block.media_count, 'Bild', 'Bilder') }}
      </span>
    </span>
  </button>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { safeBlockColor } from '../utils/blockColor'
import { formatDuration } from '../utils/duration'
import { countLabel, usageLabel } from '../utils/libraryLabels'
import type { LibraryBlockList } from '@/types/training'

const props = defineProps<{ block: LibraryBlockList }>()
const emit = defineEmits<{ open: [block: LibraryBlockList] }>()

// The category colour only tints the band; text keeps the theme colour (DES-01.10b).
const categoryStyle = computed(() => {
  const color = safeBlockColor(props.block.category_color) ?? safeBlockColor(props.block.color)
  return color ? { '--category-color': color } : {}
})
</script>

<style scoped>
.library-card {
  --category-color: var(--jf-color-text-muted);
  display: flex;
  flex-direction: column;
  width: 100%;
  padding: 0;
  overflow: hidden;
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-lg);
  background: var(--jf-color-card);
  color: var(--jf-color-text);
  font: inherit;
  text-align: left;
  cursor: pointer;
  transition: box-shadow var(--jf-duration);
}
.library-card:hover { box-shadow: var(--jf-shadow-md); }
.library-card:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.library-card__band {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--jf-space-1);
  padding: var(--jf-space-1-5) var(--jf-space-2);
  background: color-mix(in srgb, var(--category-color) 14%, var(--jf-color-card));
  border-bottom: 2px solid color-mix(in srgb, var(--category-color) 60%, var(--jf-color-card));
}
.library-card__category {
  font-size: var(--jf-text-xs);
  font-weight: var(--jf-weight-semibold);
  text-transform: uppercase;
  letter-spacing: 0.05em;
}
.library-card__duration { display: inline-flex; align-items: center; gap: 0.35rem; font-weight: var(--jf-weight-bold); white-space: nowrap; }
.library-card__body { display: flex; flex-direction: column; gap: var(--jf-space-1); padding: var(--jf-space-2); flex: 1; }
.library-card__title { font-size: var(--jf-text-md); font-weight: var(--jf-weight-semibold); line-height: var(--jf-leading-tight); }
.library-card__description {
  color: var(--jf-color-text-muted);
  line-height: var(--jf-leading-normal);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.library-card__tags { display: flex; flex-wrap: wrap; gap: var(--jf-space-0-5); }
.library-card__tag {
  padding: 0.125rem var(--jf-space-1);
  border-radius: var(--jf-radius-sm);
  background: var(--jf-color-ground);
  font-size: var(--jf-text-xs);
}
.library-card__footer {
  display: flex;
  flex-wrap: wrap;
  gap: var(--jf-space-1) var(--jf-space-2);
  padding: var(--jf-space-1-5) var(--jf-space-2);
  border-top: 1px solid var(--jf-color-border);
  color: var(--jf-color-text-muted);
  font-size: var(--jf-text-sm);
}
.library-card__footer .pi { font-size: 0.85em; }
</style>
