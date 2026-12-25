<template>
  <div class="filter-field" role="group" :aria-label="`Filter ${filterLabel(column)}`">
    <QualificationsFilter
      v-if="filter.kind === 'qualifications'"
      :column="column"
      :options="filter.options"
      :filters="filters"
      @update:filters="emit('update:filters', $event)"
      @show-columns="emit('show-columns', $event)"
    />
    <QualificationStateChoice
      v-else-if="filter.kind === 'qualification'"
      :name="column.key"
      :state="filters[column.key] ?? ''"
      :days="filters[`${column.key}.days`]"
      @change="(state, days) => set({ [column.key]: state, ...(state === 'expiring' && days ? { [`${column.key}.days`]: days } : {}) })"
    />

    <InputText
      v-if="filter.kind === 'choice' && filter.options.length > 8"
      v-model="optionSearch"
      :placeholder="`${column.label} suchen …`"
      :aria-label="`${column.label} suchen`"
      size="small"
    />
    <div v-if="filter.kind === 'choice'" class="filter-field__options">
      <label v-for="option in shownOptions" :key="option.value" class="filter-field__option">
        <Checkbox :model-value="selected" :value="option.value" @update:model-value="choose($event)" />
        <span v-if="option.color" class="filter-field__dot" :style="{ backgroundColor: option.color }" aria-hidden="true"></span>
        <span>{{ option.label }}</span>
      </label>
      <p v-if="!shownOptions.length" class="filter-field__hint">Nichts zur Auswahl.</p>
    </div>

    <div v-else-if="filter.kind === 'range'" class="filter-field__range">
      <label>
        <span>{{ filter.input === 'date' ? 'Von' : 'Ab' }}</span>
        <InputText :model-value="filters[`${column.key}.min`] ?? ''" v-bind="inputType" fluid @update:model-value="setBound('min', $event)" />
      </label>
      <label>
        <span>Bis</span>
        <InputText :model-value="filters[`${column.key}.max`] ?? ''" v-bind="inputType" fluid @update:model-value="setBound('max', $event)" />
      </label>
      <span v-if="filter.unit" class="filter-field__unit">{{ filter.unit }}</span>
    </div>

    <InputText
      v-else-if="filter.kind === 'text'"
      :model-value="filters[column.key] ?? ''"
      placeholder="Enthält …"
      :aria-label="`${column.label} enthält`"
      fluid
      @update:model-value="set({ [column.key]: ($event ?? '').trimStart() })"
    />

    <div v-if="radios.length" class="filter-field__options" role="radiogroup" :aria-label="column.label">
      <label v-for="radio in radios" :key="radio.label" class="filter-field__option">
        <RadioButton :model-value="radioValue" :value="radio.value" :name="`filter-${column.key}`" @update:model-value="setRadio($event)" />
        <span>{{ radio.label }}</span>
      </label>
    </div>

    <label v-if="offersMissing" class="filter-field__option filter-field__option--missing">
      <Checkbox :model-value="missing" binary @update:model-value="set($event ? { [`${column.key}.set`]: 'false' } : {})" />
      <span>Ohne Angabe</span>
    </label>

    <p v-if="filter.kind === 'text'" class="filter-field__hint">Suchtexte werden nicht in Ansichten gespeichert.</p>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import Checkbox from 'primevue/checkbox'
import InputText from 'primevue/inputtext'
import RadioButton from 'primevue/radiobutton'
import QualificationsFilter from '@/components/members/molecules/QualificationsFilter.vue'
import QualificationStateChoice from '@/components/members/molecules/QualificationStateChoice.vue'
import type { MemberColumn, MemberTableFilters } from '@/types/memberTable'
import { clearFilter, encodeValues, filterLabel, selectedValues } from '@/utils/memberColumns'

/** The controls that fit one column; each change replaces the column's whole filter. */
const props = defineProps<{ column: MemberColumn; filters: MemberTableFilters }>()
const emit = defineEmits<{ 'update:filters': [filters: MemberTableFilters]; 'show-columns': [keys: string[]] }>()

const optionSearch = ref('')
const filter = computed(() => props.column.filter!)
const selected = computed(() => selectedValues(props.column, props.filters))
const shownOptions = computed(() => {
  if (filter.value.kind !== 'choice') return []
  const term = optionSearch.value.trim().toLowerCase()
  return filter.value.options.filter((option) => option.label.toLowerCase().includes(term))
})
const inputType = computed(() =>
  filter.value.kind === 'range' && filter.value.input === 'date'
    ? { type: 'date' }
    : { type: 'number', min: 0, inputmode: 'numeric' as const },
)

const setKey = computed(() => `${props.column.key}.set`)
const missing = computed(() => props.filters[setKey.value] === 'false')
const offersMissing = computed(() => 'presence' in filter.value && filter.value.presence === true)

const radios = computed(() => {
  switch (filter.value.kind) {
    case 'boolean': return [{ value: '', label: 'Alle' }, { value: 'true', label: 'Ja' }, { value: 'false', label: 'Nein' }]
    case 'presence': return [{ value: '', label: 'Alle' }, { value: 'true', label: 'Vorhanden' }, { value: 'false', label: 'Ohne Angabe' }]
    default: return []
  }
})
const radioKey = computed(() => (filter.value.kind === 'presence' ? setKey.value : props.column.key))
const radioValue = computed(() => props.filters[radioKey.value] ?? '')

function set(values: MemberTableFilters) {
  emit('update:filters', { ...clearFilter(props.column, props.filters), ...values })
}

function setRadio(value: string) {
  set({ [radioKey.value]: value })
}

function choose(values: string[]) {
  set({ [props.column.key]: encodeValues(props.column, values) })
}

function setBound(bound: 'min' | 'max', value: string | undefined) {
  const other = bound === 'min' ? 'max' : 'min'
  const otherKey = `${props.column.key}.${other}`
  set({ [`${props.column.key}.${bound}`]: value ?? '', [otherKey]: props.filters[otherKey] ?? '' })
}
</script>

<style scoped>
.filter-field {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-1);
  min-width: 0;
}

.filter-field__options {
  display: flex;
  flex-direction: column;
  max-height: 18rem;
  overflow-y: auto;
}

.filter-field__option {
  display: flex;
  align-items: center;
  gap: var(--jf-space-1);
  min-height: var(--jf-touch-target);
  padding: 0 var(--jf-space-0-5);
  border-radius: var(--jf-radius-sm);
  cursor: pointer;
}

.filter-field__option:hover {
  background: var(--surface-hover);
}

.filter-field__option--missing {
  border-top: 1px solid var(--jf-color-border);
  border-radius: 0;
  color: var(--jf-color-text-muted);
}

.filter-field__dot {
  flex: none;
  width: 10px;
  height: 10px;
  border-radius: 999px;
  box-shadow: 0 0 0 1px var(--jf-color-border);
}

.filter-field__range {
  display: flex;
  align-items: flex-end;
  gap: var(--jf-space-1);
}

.filter-field__range label {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
  font-size: var(--jf-text-sm);
  color: var(--jf-color-text-muted);
}

.filter-field__range :deep(input) {
  min-height: var(--jf-touch-target);
}

.filter-field__unit {
  line-height: var(--jf-touch-target);
  color: var(--jf-color-text-muted);
}

.filter-field__hint {
  margin: 0;
  font-size: var(--jf-text-xs);
  color: var(--jf-color-text-muted);
}
</style>
