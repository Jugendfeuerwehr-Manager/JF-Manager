<template>
  <details class="new-audience">
    <summary>Betreuende und Sichtbarkeit<span v-if="summary" class="new-audience__summary">{{ summary }}</span></summary>
    <div class="new-audience__body">
      <AudiencePicker v-model="selection" :department="department" :uid="uid" />
      <label class="new-audience__check"><input v-model="restricted" type="checkbox" :aria-describedby="`${uid}-restricted-hint`">Nur ausgewählte Betreuende sehen diesen Dienst</label>
      <p :id="`${uid}-restricted-hint`" class="new-audience__hint">
        Für andere unsichtbar, auch in Kalender, Dienstbuch und Portal. Alle, die in der Abteilung Dienste planen, sehen ihn weiterhin.
      </p>
    </div>
  </details>
</template>

<script setup lang="ts">
/** Who is asked and who may know a service, already while creating it: publishing announces it at once (issue #57). */
import { computed } from 'vue'
import AudiencePicker from './AudiencePicker.vue'
import type { NewServiceAudience } from '@/types/staffAudience'

const props = defineProps<{ department: number, modelValue: NewServiceAudience, uid: string }>()
const emit = defineEmits<{ 'update:modelValue': [value: NewServiceAudience] }>()

const selection = computed({
  get: () => ({ circles: props.modelValue.circles, users: props.modelValue.users }),
  set: value => emit('update:modelValue', { ...props.modelValue, ...value }),
})
const restricted = computed({
  get: () => props.modelValue.restricted,
  set: value => emit('update:modelValue', { ...props.modelValue, restricted: value }),
})
const summary = computed(() => {
  const chosen = props.modelValue.circles.length + props.modelValue.users.length
  return [chosen ? 'eigene Auswahl' : '', props.modelValue.restricted ? 'verborgen' : ''].filter(Boolean).join(', ')
})
</script>

<style scoped>
.new-audience { border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); }
summary { display: flex; align-items: center; gap: var(--jf-space-1); min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1-5); font-weight: var(--jf-weight-semibold); cursor: pointer; }
summary::before { content: '▸'; color: var(--jf-color-text-muted); }
details[open] > summary::before { content: '▾'; }
summary:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.new-audience__summary { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-medium); }
.new-audience__body { display: grid; gap: var(--jf-space-1); padding: var(--jf-space-1) var(--jf-space-1-5) var(--jf-space-1-5); }
.new-audience__check { display: flex; align-items: center; gap: var(--jf-space-1); min-height: var(--jf-touch-target); }
.new-audience__check input { flex: none; width: 1.1rem; height: 1.1rem; }
.new-audience__hint { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
</style>
