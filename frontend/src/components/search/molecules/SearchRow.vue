<template>
  <span class="row-icon"><i :class="icon" aria-hidden="true"></i></span>
  <span class="row-text">
    <HighlightedText class="row-title" :text="title" :query="query" />
    <span v-if="subtitle" class="row-subtitle">{{ subtitle }}</span>
  </span>
  <span v-if="exactCode" class="row-tag">Code passt genau</span>
  <span v-for="department in departments" :key="department.id ?? 'none'" class="row-tag row-department">
    <span class="row-dot" :style="{ backgroundColor: department.color }" aria-hidden="true"></span>{{ department.name }}
  </span>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import HighlightedText from '@/components/search/atoms/HighlightedText.vue'
import type { SearchDepartment, SearchEntry } from '@/types/search'

const props = defineProps<{ entry: SearchEntry; query: string; showDepartments: boolean }>()

const icon = computed(() => (props.entry.type === 'record' ? props.entry.result.icon : props.entry.shortcut.icon))
const title = computed(() => (props.entry.type === 'record' ? props.entry.result.title : props.entry.shortcut.label))
const subtitle = computed(() => (props.entry.type === 'record' ? props.entry.result.subtitle : props.entry.shortcut.description))
const exactCode = computed(() => props.entry.type === 'record' && props.entry.result.exact_code)
const departments = computed<SearchDepartment[]>(() => {
  if (props.entry.type !== 'record') return []
  const { open_in: openIn, departments: own } = props.entry.result
  // Outside the active department the row always says where the record is.
  if (openIn) return own.length ? own : [openIn]
  return props.showDepartments ? own : []
})
</script>

<style scoped>
.row-icon { display: grid; place-items: center; flex: none; width: 36px; height: 36px; border-radius: var(--jf-radius-md); background: var(--surface-hover); color: var(--jf-color-text-muted); }
.row-text { display: flex; flex: 1; flex-direction: column; min-width: 0; }
.row-title { overflow-wrap: anywhere; font-weight: var(--jf-weight-semibold); line-height: var(--jf-leading-tight); }
.row-subtitle { overflow: hidden; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); text-overflow: ellipsis; white-space: nowrap; }
.row-tag { flex: none; color: var(--jf-color-text-muted); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-semibold); }
.row-department { display: inline-flex; align-items: center; gap: var(--jf-space-0-5); max-width: 40%; }
.row-dot { flex: none; width: 10px; height: 10px; border: 1px solid var(--jf-color-border); border-radius: 50%; background: var(--jf-color-text-muted); }
/* Small screens: the department gets its own line below the title. */
@media (max-width: 1023px) { .row-department { flex: 0 0 100%; max-width: none; margin: calc(-1 * var(--jf-space-1)) 0 var(--jf-space-0-5) calc(36px + var(--jf-space-1-5)); } }
</style>
