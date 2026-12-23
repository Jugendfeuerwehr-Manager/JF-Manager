<template>
  <div class="audience">
    <p v-if="store.choicesLoading && !choices" class="audience__hint" role="status"><i class="pi pi-spin pi-spinner" aria-hidden="true"></i> Personenkreise werden geladen …</p>
    <p v-else-if="!choices" class="audience__error" role="alert">
      <i class="pi pi-exclamation-circle" aria-hidden="true"></i>{{ store.choicesError ?? 'Die Personenkreise sind nicht verfügbar.' }}
      <Button label="Erneut laden" size="small" text @click="store.fetchChoices(department, true)" />
    </p>
    <template v-else>
      <fieldset v-if="circles.length" class="audience__circles" :disabled="disabled">
        <legend>Personenkreise</legend>
        <label v-for="circle in circles" :key="circle.id" class="audience__circle">
          <input type="checkbox" :checked="modelValue.circles.includes(circle.id)" @change="toggleCircle(circle.id)">
          <span>{{ circle.name }}<span class="audience__hint"> · {{ peopleCount(circle.member_ids.length) }}<template v-if="circle.archived">, archiviert</template></span></span>
        </label>
      </fieldset>
      <div class="audience__field">
        <label :for="`${uid}-people`">Einzelne Personen</label>
        <MultiSelect
          :model-value="modelValue.users"
          :input-id="`${uid}-people`"
          :options="people"
          option-label="name"
          option-value="id"
          filter
          display="chip"
          placeholder="Keine"
          :disabled="disabled"
          class="audience__select"
          @update:model-value="(users: number[]) => emit('update:modelValue', { ...modelValue, users })"
        />
      </div>
      <p class="audience__hint" role="status">
        <strong>{{ empty ? 'Ohne Auswahl gilt der Standardkreis der Abteilung' : 'Ausgewählt' }}: {{ peopleCount(reached.length) }}</strong><template v-if="reached.length"> – {{ reached.join(', ') }}</template>
      </p>
    </template>
  </div>
</template>

<script setup lang="ts">
/** Chooses the staff of one service: circles, single people, or neither (issue #57). */
import { computed, watch } from 'vue'
import Button from 'primevue/button'
import MultiSelect from 'primevue/multiselect'
import { useStaffAudienceStore } from '@/stores/staffAudience'
import type { AudienceSelection } from '@/types/staffAudience'

const props = defineProps<{ department: number, modelValue: AudienceSelection, uid: string, disabled?: boolean }>()
const emit = defineEmits<{ 'update:modelValue': [value: AudienceSelection] }>()
const store = useStaffAudienceStore()

watch(() => props.department, (id) => { void store.fetchChoices(id) }, { immediate: true })

const choices = computed(() => store.choices[props.department] ?? null)
// An archived circle only stays visible where it is still chosen.
const circles = computed(() => (choices.value?.circles ?? []).filter(circle => !circle.archived || props.modelValue.circles.includes(circle.id)))
/** People who left the department since stay listed, so that they can be removed. */
const people = computed(() => {
  const known = choices.value?.people ?? []
  const ids = new Set(known.map(person => person.id))
  const gone = props.modelValue.users.filter(id => !ids.has(id)).map(id => ({ id, name: 'Nicht mehr in der Abteilung' }))
  return [...known, ...gone]
})
const empty = computed(() => !props.modelValue.circles.length && !props.modelValue.users.length)
const reached = computed(() => store.reachedPeople(props.department, props.modelValue))
const peopleCount = (count: number) => (count === 1 ? '1 Person' : `${count} Personen`)

function toggleCircle(id: number) {
  const chosen = props.modelValue.circles
  emit('update:modelValue', { ...props.modelValue, circles: chosen.includes(id) ? chosen.filter(item => item !== id) : [...chosen, id] })
}
</script>

<style scoped>
.audience { display: grid; gap: var(--jf-space-1-5); min-width: 0; }
.audience__circles { display: flex; flex-wrap: wrap; gap: var(--jf-space-0-5) var(--jf-space-3); margin: 0; padding: 0; border: 0; }
.audience legend, .audience__field > label { margin-bottom: var(--jf-space-0-5); padding: 0; font-weight: var(--jf-weight-semibold); }
.audience__circle { display: flex; align-items: center; gap: var(--jf-space-1); min-height: var(--jf-touch-target); cursor: pointer; }
.audience__circle input { width: 1.1rem; height: 1.1rem; }
.audience__field { display: grid; min-width: 0; }
.audience__select { width: 100%; min-width: 0; min-height: var(--jf-touch-target); }
.audience__select :deep(.p-multiselect-label) { flex-wrap: wrap; }
.audience__hint { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); overflow-wrap: anywhere; }
.audience__error { margin: 0; color: var(--p-red-700); font-size: var(--jf-text-sm); }
.audience__error i { margin-right: var(--jf-space-0-5); }
.app-dark .audience__error { color: var(--p-red-300); }
</style>
