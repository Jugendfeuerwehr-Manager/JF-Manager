<template>
  <fieldset class="times" :disabled="disabled">
    <legend>{{ label }}</legend>
    <p v-if="hint" class="times__hint">{{ hint }}</p>
    <ul v-if="modelValue.length" class="times__list">
      <li v-for="hours in modelValue" :key="hours">
        {{ hoursLabel(hours) }} {{ before }}
        <button v-if="!disabled" type="button" :aria-label="`Erinnerung ${hoursLabel(hours)} ${before} entfernen`" @click="remove(hours)"><i class="pi pi-times" aria-hidden="true"></i></button>
      </li>
    </ul>
    <p v-else class="times__hint">Keine Erinnerung.</p>
    <div v-if="!disabled && modelValue.length < MAX" class="times__add">
      <label :for="`${uid}-add`" class="times__sr">{{ label }}: Zeitpunkt hinzufügen</label>
      <select :id="`${uid}-add`" class="times__input" @change="add">
        <option value="">Zeitpunkt hinzufügen …</option>
        <option v-for="hours in available" :key="hours" :value="hours">{{ hoursLabel(hours) }} {{ before }}</option>
      </select>
    </div>
  </fieldset>
</template>

<script setup lang="ts">
/** One series of reminders, given in hours before the deadline or the start (issue #57). */
import { computed } from 'vue'
import { hoursLabel } from '@/utils/duties'

const MAX = 6
const PRESETS = [1, 2, 3, 6, 12, 24, 48, 72, 96, 120, 168, 240, 336]

const props = defineProps<{ modelValue: number[], label: string, before: string, uid: string, hint?: string, disabled?: boolean }>()
const emit = defineEmits<{ 'update:modelValue': [hours: number[]] }>()
const available = computed(() => PRESETS.filter(hours => !props.modelValue.includes(hours)))

function add(event: Event) {
  const select = event.target as HTMLSelectElement
  const hours = Number(select.value)
  select.value = ''
  if (!hours) return
  emit('update:modelValue', [...props.modelValue, hours].sort((a, b) => b - a))
}
function remove(hours: number) {
  emit('update:modelValue', props.modelValue.filter(item => item !== hours))
}
</script>

<style scoped>
.times { display: grid; gap: var(--jf-space-1); align-content: start; margin: 0; padding: 0; border: 0; min-width: 0; }
legend { padding: 0; margin-bottom: var(--jf-space-0-5); font-weight: var(--jf-weight-semibold); }
.times__hint { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.times__list { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); margin: 0; padding: 0; list-style: none; }
.times__list li { display: inline-flex; align-items: center; min-height: var(--jf-touch-target); padding: 0 var(--jf-space-0-5) 0 var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: 999px; font-size: var(--jf-text-sm); }
.times__list button { display: inline-grid; place-items: center; width: 2.25rem; height: 2.25rem; border: 0; border-radius: 999px; background: transparent; color: var(--jf-color-text-muted); cursor: pointer; }
.times__list button:focus-visible { outline: var(--jf-focus-ring); }
.times[disabled] li { padding-right: var(--jf-space-1-5); }
.times__input { min-height: var(--jf-touch-target); max-width: 100%; padding: 0 var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-sm); background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; }
.times__sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
