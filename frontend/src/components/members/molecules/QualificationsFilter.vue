<template>
  <div class="qualifications-filter">
    <fieldset class="qualifications-filter__types">
      <legend>Welche?</legend>
      <InputText
        v-if="options.length > 6"
        v-model="search"
        placeholder="Qualifikation suchen …"
        aria-label="Qualifikation suchen"
        fluid
        class="qualifications-filter__search"
      />
      <div class="qualifications-filter__options">
        <label v-for="option in shown" :key="option.value" class="qualifications-filter__option">
          <Checkbox :model-value="selected" :value="option.value" @update:model-value="choose($event)" />
          <span>{{ option.label }}</span>
        </label>
        <p v-if="!shown.length" class="qualifications-filter__hint">Nichts zur Auswahl.</p>
      </div>
      <p v-if="!selected.length" class="qualifications-filter__hint">Ohne Auswahl zählen alle Qualifikationen.</p>
    </fieldset>

    <fieldset v-if="selected.length > 1">
      <legend>Was muss zutreffen?</legend>
      <SelectButton
        :model-value="match"
        :options="MATCHES"
        option-label="label"
        option-value="value"
        :allow-empty="false"
        aria-label="Was muss zutreffen?"
        class="qualifications-filter__match"
        @update:model-value="set({ match: $event })"
      />
    </fieldset>

    <fieldset>
      <legend>Zustand</legend>
      <QualificationStateChoice
        :name="column.key"
        :state="state"
        :days="filters[`${column.key}.days`]"
        @change="(next, days) => set({ state: next, days })"
      />
    </fieldset>

    <Button
      v-if="selected.length"
      :label="selected.length === 1 ? 'Als Spalte zeigen' : 'Als Spalten zeigen'"
      icon="pi pi-table"
      severity="secondary"
      outlined
      class="qualifications-filter__columns"
      @click="emit('show-columns', selected.map((id) => `qualification.${id}`))"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import InputText from 'primevue/inputtext'
import SelectButton from 'primevue/selectbutton'
import QualificationStateChoice from '@/components/members/molecules/QualificationStateChoice.vue'
import type { FilterOption, MemberColumn, MemberTableFilters } from '@/types/memberTable'
import { clearFilter, selectedValues } from '@/utils/memberColumns'

/** Several qualifications in one state: "Erste Hilfe oder Funk läuft in 60 Tagen ab". */
const props = defineProps<{ column: MemberColumn; options: FilterOption[]; filters: MemberTableFilters }>()
const emit = defineEmits<{ 'update:filters': [filters: MemberTableFilters]; 'show-columns': [keys: string[]] }>()

const MATCHES = [
  { value: 'any', label: 'Mindestens eine' },
  { value: 'all', label: 'Alle gewählten' },
]

const search = ref('')
const shown = computed(() => {
  const term = search.value.trim().toLowerCase()
  return props.options.filter((option) => option.label.toLowerCase().includes(term))
})
const selected = computed(() => selectedValues(props.column, props.filters))
const match = computed(() => props.filters[`${props.column.key}.match`] ?? 'any')
const state = computed(() => props.filters[`${props.column.key}.state`] ?? (selected.value.length ? 'valid' : ''))

function set(changes: { ids?: string[]; match?: string; state?: string; days?: string }) {
  const { key } = props.column
  const ids = changes.ids ?? selected.value
  const nextState = changes.state ?? props.filters[`${key}.state`] ?? ''
  const days = 'days' in changes ? changes.days : props.filters[`${key}.days`]
  const next = clearFilter(props.column, props.filters)
  if (ids.length) next[key] = ids.join(',')
  if (nextState) next[`${key}.state`] = nextState
  if (ids.length > 1 && (changes.match ?? match.value) === 'all') next[`${key}.match`] = 'all'
  if (nextState === 'expiring' && days) next[`${key}.days`] = days
  emit('update:filters', next)
}

function choose(ids: string[]) {
  set({ ids })
}
</script>

<style scoped>
.qualifications-filter {
  display: grid;
  align-content: start;
  gap: var(--jf-space-2);
}

/* In the popover of the table: types on the left, everything else next to them. */
@media (min-width: 768px) {
  .qualifications-filter {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    grid-template-rows: auto auto 1fr;
    gap: var(--jf-space-2) var(--jf-space-3);
  }

  .qualifications-filter__types {
    grid-row: 1 / span 4;
  }
}

fieldset {
  min-width: 0;
  margin: 0;
  padding: 0;
  border: 0;
}

legend {
  margin-bottom: var(--jf-space-0-5);
  padding: 0;
  color: var(--jf-color-text-muted);
  font-size: var(--jf-text-sm);
  font-weight: var(--jf-weight-semibold);
}

.qualifications-filter__search {
  min-height: var(--jf-touch-target);
  margin-bottom: var(--jf-space-0-5);
}

.qualifications-filter__options {
  display: flex;
  flex-direction: column;
  max-height: 14rem;
  overflow-y: auto;
}

.qualifications-filter__option {
  display: flex;
  flex: none;
  align-items: center;
  gap: var(--jf-space-1);
  min-height: var(--jf-touch-target);
  padding: 0 var(--jf-space-0-5);
  border-radius: var(--jf-radius-sm);
  cursor: pointer;
}

.qualifications-filter__option:hover {
  background: var(--surface-hover);
}

.qualifications-filter__match {
  display: flex;
}

.qualifications-filter__match :deep(.p-togglebutton) {
  flex: 1;
  min-height: var(--jf-touch-target);
}

.qualifications-filter__hint {
  margin: var(--jf-space-0-5) 0 0;
  color: var(--jf-color-text-muted);
  font-size: var(--jf-text-xs);
}

.qualifications-filter__columns {
  min-height: var(--jf-touch-target);
}
</style>
