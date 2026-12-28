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

    <div v-if="isMobile || columns.length" class="toolbar__filters" :class="{ 'toolbar__filters--strip': isMobile }" role="group" aria-label="Filter">
      <button v-if="isMobile" type="button" class="toolbar__all" :class="{ 'toolbar__all--active': activeCount }" aria-haspopup="dialog" @click="openSheet(null)">
        <i class="pi pi-filter" aria-hidden="true"></i>Filter<strong v-if="activeCount" class="toolbar__count">{{ activeCount }}</strong>
      </button>
      <i v-else class="pi pi-filter toolbar__filters-icon" aria-hidden="true"></i>
      <span v-for="column in chips" :key="column.key" class="chip" :class="{ 'chip--active': summaries[column.key] }">
        <button type="button" class="chip__open" aria-haspopup="dialog" @click="openChip($event, column.key)">
          <span class="chip__label">{{ filterLabel(column) }}<template v-if="summaries[column.key]">:</template></span>
          <strong v-if="summaries[column.key]">{{ summaries[column.key] }}</strong>
          <i v-else class="pi pi-chevron-down" aria-hidden="true"></i>
        </button>
        <button v-if="summaries[column.key]" type="button" class="chip__clear" :aria-label="`Filter ${filterLabel(column)} entfernen`" @click="emit('update:filters', clearFilter(column, filters))">
          <i class="pi pi-times" aria-hidden="true"></i>
        </button>
      </span>
      <Button v-if="activeCount && !isMobile" label="Alle zurücksetzen" size="small" text class="toolbar__reset" @click="emit('reset')" />
    </div>

    <Popover ref="popover" class="member-filter-popover" @hide="openKey = null">
      <div v-if="openColumn" class="toolbar__popover" :class="{ 'toolbar__popover--wide': openColumn.filter?.kind === 'qualifications' }">
        <h2>{{ filterLabel(openColumn) }}</h2>
        <MemberFilterField :key="openColumn.key" :column="openColumn" :filters="filters" @update:filters="emit('update:filters', $event)" @show-columns="showColumns" />
      </div>
    </Popover>

    <!-- Phone: all filters as a list, one filter per screen, the number of matches always in view. -->
    <AppDrawer v-model:visible="sheetOpen" position="bottom" role="dialog" aria-label="Filter und Sortierung" class="member-filter-sheet">
      <template #header>
        <div class="sheet__header">
          <Button v-if="sheetColumn" icon="pi pi-arrow-left" text severity="secondary" aria-label="Alle Filter" class="toolbar__button" @click="sheetKey = null" />
          <h2>{{ sheetColumn ? filterLabel(sheetColumn) : 'Filter und Sortierung' }}</h2>
          <Button v-if="sheetColumn && summaries[sheetColumn.key]" label="Entfernen" text class="toolbar__button" @click="emit('update:filters', clearFilter(sheetColumn, filters))" />
        </div>
      </template>
      <MemberFilterField v-if="sheetColumn" :key="sheetColumn.key" :column="sheetColumn" :filters="filters" @update:filters="emit('update:filters', $event)" @show-columns="showColumns" />
      <div v-else class="sheet">
        <div class="sheet__sort">
          <label for="member-sort">Sortieren nach</label>
          <Select
            :model-value="sortValue"
            label-id="member-sort"
            :options="sortOptions"
            option-label="label"
            option-value="value"
            fluid
            aria-label="Sortieren nach"
            @update:model-value="chooseSort"
          />
        </div>
        <ul class="sheet__list">
          <li v-for="column in columns" :key="column.key">
            <button type="button" class="sheet__row" @click="sheetKey = column.key">
              <span>{{ filterLabel(column) }}</span>
              <strong v-if="summaries[column.key]">{{ summaries[column.key] }}</strong>
              <i class="pi pi-chevron-right" aria-hidden="true"></i>
            </button>
          </li>
        </ul>
        <p class="sheet__hint">
          Filter gibt es für jede eingeblendete Spalte.
          <button type="button" class="sheet__link" @click="openColumns">Spalten wählen</button>
        </p>
      </div>
      <template #footer>
        <div class="sheet__footer">
          <Button label="Zurücksetzen" severity="secondary" text class="toolbar__button" :disabled="!activeCount" @click="emit('reset')" />
          <Button :label="resultLabel" :loading="loading" class="sheet__done" @click="sheetOpen = false" />
        </div>
      </template>
    </AppDrawer>
  </section>
</template>

<script setup lang="ts">
import { computed, nextTick, ref } from 'vue'
import Button from 'primevue/button'
import AppDrawer from '@/components/common/AppDrawer.vue'
import IconField from 'primevue/iconfield'
import InputIcon from 'primevue/inputicon'
import InputText from 'primevue/inputtext'
import Popover from 'primevue/popover'
import Select from 'primevue/select'
import MemberFilterField from '@/components/members/molecules/MemberFilterField.vue'
import { useMobile } from '@/composables/useMobile'
import type { MemberColumn, MemberTableFilters } from '@/types/memberTable'
import { clearFilter, filterLabel, filterSummary } from '@/utils/memberColumns'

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
  'show-columns': [keys: string[]]
  'search-focus': []
  'search-esc': []
}>()

const { isMobile } = useMobile()
const popover = ref<InstanceType<typeof Popover> | null>(null)
const openKey = ref<string | null>(null)
const sheetOpen = ref(false)
const sheetKey = ref<string | null>(null)

const openColumn = computed(() => props.columns.find((column) => column.key === openKey.value))
const sheetColumn = computed(() => props.columns.find((column) => column.key === sheetKey.value))
const summaries = computed(() => Object.fromEntries(props.columns.map((column) => [column.key, filterSummary(column, props.filters)])))
const activeCount = computed(() => Object.values(summaries.value).filter(Boolean).length)
/** On the phone active filters come first, so they are in view without scrolling the strip. */
const chips = computed(() => {
  if (!isMobile.value) return props.columns
  return [...props.columns].sort((a, b) => Number(!summaries.value[a.key]) - Number(!summaries.value[b.key]))
})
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

function openSheet(key: string | null) {
  sheetKey.value = key
  sheetOpen.value = true
}

function openChip(event: MouseEvent, key: string) {
  if (isMobile.value) openSheet(key)
  else void openFilter(event, key)
}

function showColumns(keys: string[]) {
  popover.value?.hide()
  sheetOpen.value = false
  emit('show-columns', keys)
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

.toolbar__popover--wide {
  width: min(40rem, 90vw);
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

.sheet__header {
  display: flex;
  flex: 1;
  align-items: center;
  gap: var(--jf-space-1);
  min-width: 0;
}

.sheet__header h2 {
  flex: 1;
  min-width: 0;
  margin: 0;
  font-size: var(--jf-text-lg);
  overflow-wrap: anywhere;
}

.sheet__list {
  margin: 0;
  padding: 0;
  list-style: none;
}

.sheet__list li + li {
  border-top: 1px solid var(--jf-color-border);
}

.sheet__row {
  display: flex;
  align-items: center;
  gap: var(--jf-space-1);
  width: 100%;
  min-height: 3.25rem;
  padding: var(--jf-space-0-5) 0;
  border: 0;
  background: none;
  color: var(--jf-color-text);
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.sheet__row span {
  flex: 1;
}

.sheet__row strong {
  max-width: 60%;
  color: var(--jf-color-primary);
  font-size: var(--jf-text-sm);
  text-align: right;
}

.sheet__row i {
  color: var(--jf-color-text-muted);
  font-size: 0.8rem;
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

.toolbar__filters--strip {
  flex-wrap: nowrap;
  overflow-x: auto;
  scrollbar-width: none;
  /* Room for focus rings, which overflow would cut. */
  padding: 2px;
}

.toolbar__filters--strip .chip {
  flex: none;
  /* Next to the filter button, so the way to remove it stays in view. */
  max-width: calc(100vw - 10.5rem);
}

.toolbar__all {
  position: sticky;
  left: 0;
  z-index: 1;
  display: inline-flex;
  flex: none;
  align-items: center;
  gap: var(--jf-space-0-5);
  min-height: calc(var(--jf-touch-target) + 2px);
  padding: 0 var(--jf-space-1-5);
  border: 1px solid var(--jf-color-border);
  border-radius: 999px;
  background: var(--jf-color-card);
  color: var(--jf-color-text);
  font: inherit;
  font-size: var(--jf-text-sm);
  font-weight: var(--jf-weight-semibold);
  cursor: pointer;
}

.toolbar__all--active {
  border-color: var(--jf-color-primary);
}

.toolbar__all:focus-visible,
.sheet__row:focus-visible {
  outline: var(--jf-focus-ring);
  outline-offset: 1px;
}

.toolbar__count {
  min-width: 1.4rem;
  border-radius: 999px;
  background: var(--jf-color-primary);
  color: var(--p-primary-contrast-color);
  line-height: 1.4rem;
  text-align: center;
}

.sheet__done {
  flex: 1;
  min-height: var(--jf-touch-target);
}

@media (max-width: 767px) {
  .toolbar__main {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
  }

  .toolbar__search {
    grid-column: 1 / -1;
  }
}
</style>

<style>
.p-drawer-mask .member-filter-sheet.p-drawer { height: auto; max-height: 88dvh; border-radius: var(--jf-radius-lg) var(--jf-radius-lg) 0 0; }
</style>
