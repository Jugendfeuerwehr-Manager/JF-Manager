<template>
  <section class="toolbar" aria-label="Suche, Ansicht und Filter">
    <div class="toolbar__main">
      <IconField class="toolbar__search">
        <InputIcon class="pi pi-search" />
        <InputText
          :model-value="search"
          placeholder="Name suchen …"
          aria-label="Mitglieder suchen"
          fluid
          @focus="emit('search-focus')"
          @update:model-value="emit('update:search', $event ?? '')"
          @keydown.esc="emit('search-esc')"
        />
      </IconField>
      <slot name="view" />
      <Button
        v-if="isMobile"
        :label="activeCount ? `Filter (${activeCount})` : 'Filter'"
        icon="pi pi-filter"
        :severity="activeCount ? 'primary' : 'secondary'"
        outlined
        class="toolbar__button"
        aria-haspopup="dialog"
        @click="sheetOpen = true"
      />
      <Button
        :label="isMobile ? undefined : 'Spalten'"
        icon="pi pi-sliders-h"
        aria-label="Spalten wählen"
        severity="secondary"
        outlined
        class="toolbar__button"
        aria-haspopup="dialog"
        @click="emit('columns')"
      />
    </div>

    <div v-if="!isMobile && columns.length" class="toolbar__filters" role="group" aria-label="Filter">
      <i class="pi pi-filter toolbar__filters-icon" aria-hidden="true"></i>
      <span v-for="column in columns" :key="column.key" class="chip" :class="{ 'chip--active': summaries[column.key] }">
        <button type="button" class="chip__open" aria-haspopup="dialog" @click="openFilter($event, column.key)">
          <span class="chip__label">{{ column.label }}<template v-if="summaries[column.key]">:</template></span>
          <strong v-if="summaries[column.key]">{{ summaries[column.key] }}</strong>
          <i v-else class="pi pi-chevron-down" aria-hidden="true"></i>
        </button>
        <button v-if="summaries[column.key]" type="button" class="chip__clear" :aria-label="`Filter ${column.label} entfernen`" @click="emit('update:filters', clearFilter(column, filters))">
          <i class="pi pi-times" aria-hidden="true"></i>
        </button>
      </span>
      <Button v-if="activeCount" label="Alle zurücksetzen" size="small" text class="toolbar__reset" @click="emit('reset')" />
    </div>

    <Popover ref="popover" class="member-filter-popover" @hide="openKey = null">
      <div v-if="openColumn" class="toolbar__popover">
        <h2>{{ openColumn.label }}</h2>
        <MemberFilterField :key="openColumn.key" :column="openColumn" :filters="filters" @update:filters="emit('update:filters', $event)" />
      </div>
    </Popover>

    <Drawer v-model:visible="sheetOpen" position="bottom" header="Filter und Sortierung" class="member-filter-sheet">
      <div class="sheet">
        <div class="sheet__sort">
          <label for="member-sort">Sortieren nach</label>
          <Select
            :model-value="sortValue"
            input-id="member-sort"
            :options="sortOptions"
            option-label="label"
            option-value="value"
            fluid
            @update:model-value="chooseSort"
          />
        </div>
        <details v-for="column in columns" :key="column.key" class="sheet__filter" :open="columns.length <= 2 || undefined">
          <summary>
            <span>{{ column.label }}</span>
            <strong v-if="summaries[column.key]">{{ summaries[column.key] }}</strong>
            <i class="pi pi-chevron-down" aria-hidden="true"></i>
          </summary>
          <MemberFilterField :column="column" :filters="filters" @update:filters="emit('update:filters', $event)" />
        </details>
        <p class="sheet__hint">
          Filter gibt es für jede eingeblendete Spalte.
          <button type="button" class="sheet__link" @click="openColumns">Spalten wählen</button>
        </p>
      </div>
      <template #footer>
        <div class="sheet__footer">
          <Button label="Zurücksetzen" severity="secondary" text :disabled="!activeCount" @click="emit('reset')" />
          <Button :label="resultLabel" :loading="loading" @click="sheetOpen = false" />
        </div>
      </template>
    </Drawer>
  </section>
</template>

<script setup lang="ts">
import { computed, nextTick, ref } from 'vue'
import Button from 'primevue/button'
import Drawer from 'primevue/drawer'
import IconField from 'primevue/iconfield'
import InputIcon from 'primevue/inputicon'
import InputText from 'primevue/inputtext'
import Popover from 'primevue/popover'
import Select from 'primevue/select'
import MemberFilterField from '@/components/members/molecules/MemberFilterField.vue'
import { useMobile } from '@/composables/useMobile'
import type { MemberColumn, MemberTableFilters } from '@/types/memberTable'
import { clearFilter, filterSummary } from '@/utils/memberColumns'

interface Props {
  search: string
  filters: MemberTableFilters
  /** Columns whose filter is on offer. */
  columns: MemberColumn[]
  sortColumns: MemberColumn[]
  sortField: string
  sortOrder: 1 | -1
  total: number
  loading?: boolean
}

const props = withDefaults(defineProps<Props>(), { loading: false })
const emit = defineEmits<{
  'update:search': [value: string]
  'update:filters': [filters: MemberTableFilters]
  sort: [field: string, order: 1 | -1]
  reset: []
  columns: []
  'search-focus': []
  'search-esc': []
}>()

const { isMobile } = useMobile()
const popover = ref<InstanceType<typeof Popover> | null>(null)
const openKey = ref<string | null>(null)
const sheetOpen = ref(false)

const openColumn = computed(() => props.columns.find((column) => column.key === openKey.value))
const summaries = computed(() => Object.fromEntries(props.columns.map((column) => [column.key, filterSummary(column, props.filters)])))
const activeCount = computed(() => Object.values(summaries.value).filter(Boolean).length)
const resultLabel = computed(() => (props.total === 1 ? '1 Mitglied anzeigen' : `${props.total} Mitglieder anzeigen`))

const sortOptions = computed(() =>
  props.sortColumns.flatMap((column) => {
    const [up, down] = column.sortLabels ?? ['aufsteigend', 'absteigend']
    return [
      { value: column.sortField!, label: `${column.label}, ${up}` },
      { value: `-${column.sortField}`, label: `${column.label}, ${down}` },
    ]
  }),
)
const sortValue = computed(() => (props.sortOrder === -1 ? `-${props.sortField}` : props.sortField))

function chooseSort(value: string) {
  emit('sort', value.replace(/^-/, ''), value.startsWith('-') ? -1 : 1)
}

async function openFilter(event: MouseEvent, key: string) {
  // Another chip: move the popover there instead of only closing it.
  const target = event.currentTarget as HTMLElement
  if (openKey.value === key) {
    popover.value?.hide()
    return
  }
  popover.value?.hide()
  await nextTick()
  openKey.value = key
  popover.value?.show(event, target)
}

function openColumns() {
  sheetOpen.value = false
  emit('columns')
}
</script>

<style scoped>
.toolbar {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-1-5);
}

.toolbar__main {
  display: flex;
  align-items: center;
  gap: var(--jf-space-1);
}

.toolbar__search {
  flex: 1;
  min-width: 12rem;
}

.toolbar__search :deep(input),
.toolbar__button {
  min-height: var(--jf-touch-target);
}

.toolbar__button {
  flex: none;
}

.toolbar__filters {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--jf-space-1);
}

.toolbar__filters-icon {
  color: var(--jf-color-text-muted);
}

.chip {
  display: inline-flex;
  max-width: 24rem;
  border: 1px solid var(--jf-color-border);
  border-radius: 999px;
  background: var(--jf-color-card);
}

.chip--active {
  border-color: var(--jf-color-primary);
  background: var(--jf-color-selected);
  color: var(--jf-color-selected-text);
}

.chip button {
  display: inline-flex;
  align-items: center;
  gap: var(--jf-space-0-5);
  min-width: 0;
  min-height: var(--jf-touch-target);
  border: 0;
  border-radius: 999px;
  background: transparent;
  color: inherit;
  font: inherit;
  font-size: var(--jf-text-sm);
  white-space: nowrap;
  cursor: pointer;
}

.chip button:hover {
  background: var(--surface-hover);
}

.chip button:focus-visible {
  outline: var(--jf-focus-ring);
  outline-offset: 1px;
}

.chip__open {
  padding: 0 var(--jf-space-1-5);
}

.chip__open strong {
  overflow: hidden;
  text-overflow: ellipsis;
}

.chip__open i,
.chip__clear i {
  font-size: 0.7rem;
}

.chip__clear {
  flex: none;
  justify-content: center;
  width: var(--jf-touch-target);
}

.toolbar__popover {
  width: min(20rem, 85vw);
}

.toolbar__popover h2 {
  margin: 0 0 var(--jf-space-1);
  font-size: var(--jf-text-md);
}

.sheet {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-1);
}

.sheet__sort {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-0-5);
  margin-bottom: var(--jf-space-1);
}

.sheet__sort label {
  font-weight: var(--jf-weight-semibold);
}

.sheet__filter {
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-md);
  padding: 0 var(--jf-space-1-5);
}

.sheet__filter[open] {
  padding-bottom: var(--jf-space-1);
}

.sheet__filter summary {
  display: flex;
  align-items: center;
  gap: var(--jf-space-1);
  min-height: 3rem;
  list-style: none;
  cursor: pointer;
}

.sheet__filter summary::-webkit-details-marker {
  display: none;
}

.sheet__filter summary span {
  flex: 1;
  font-weight: var(--jf-weight-semibold);
}

.sheet__filter summary strong {
  overflow: hidden;
  max-width: 55%;
  color: var(--jf-color-primary);
  font-size: var(--jf-text-sm);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sheet__filter summary i {
  color: var(--jf-color-text-muted);
  transition: transform var(--jf-duration);
}

.sheet__filter[open] summary i {
  transform: rotate(180deg);
}

.sheet__hint {
  margin: 0;
  color: var(--jf-color-text-muted);
  font-size: var(--jf-text-sm);
}

.sheet__link {
  min-height: var(--jf-touch-target);
  padding: 0;
  border: 0;
  background: none;
  color: var(--jf-color-primary);
  font: inherit;
  text-decoration: underline;
  cursor: pointer;
}

.sheet__footer {
  display: flex;
  justify-content: space-between;
  gap: var(--jf-space-1);
}

@media (max-width: 767px) {
  .toolbar__main {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto auto;
  }

  .toolbar__search {
    grid-column: 1 / -1;
  }
}
</style>

<style>
.p-drawer-mask .member-filter-sheet.p-drawer { height: auto; max-height: 85vh; border-radius: var(--jf-radius-lg) var(--jf-radius-lg) 0 0; }
</style>
