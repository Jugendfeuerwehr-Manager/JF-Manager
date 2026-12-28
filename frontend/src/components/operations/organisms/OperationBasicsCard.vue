<template>
  <section class="card" aria-labelledby="op-basics">
    <h2 id="op-basics">Einsatzdaten</h2>
    <form class="grid" @submit.prevent="save">
      <label v-for="field in TEXT" :key="field.key" class="field">{{ field.label }}
        <InputText v-model="form[field.key]" :maxlength="field.max" :disabled="!editable" />
      </label>
      <label class="field">Alarm<InputText v-model="alarmAt" type="datetime-local" required :disabled="!editable" /></label>
      <label class="field">Ende<InputText v-model="endedAt" type="datetime-local" :disabled="!editable" /></label>
      <div v-if="editable" class="actions"><Button type="submit" label="Einsatzdaten speichern" severity="secondary" outlined :loading="store.busy" /></div>
    </form>
  </section>
</template>

<script setup lang="ts">
import { reactive, ref, watch } from 'vue'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import { useToast } from 'primevue/usetoast'
import { fromLocalInput, toLocalInput } from '@/api/operations'
import { useOperationsStore } from '@/stores/operations'
import type { Operation } from '@/types/operations'

type Key = 'keyword' | 'number' | 'place_object' | 'street' | 'postal_code' | 'city' | 'district' | 'alarmed_by'
const TEXT: { key: Key; label: string; max: number }[] = [
  { key: 'keyword', label: 'Alarmstichwort', max: 30 },
  { key: 'number', label: 'Einsatznummer', max: 15 },
  { key: 'place_object', label: 'Objekt', max: 60 },
  { key: 'street', label: 'Straße', max: 60 },
  { key: 'postal_code', label: 'PLZ', max: 10 },
  { key: 'city', label: 'Ort', max: 60 },
  { key: 'district', label: 'Ortsteil', max: 60 },
  { key: 'alarmed_by', label: 'Alarmierung durch', max: 30 },
]
const props = defineProps<{ operation: Operation; editable: boolean }>()
const store = useOperationsStore()
const toast = useToast()
const form = reactive<Record<Key, string>>({ keyword: '', number: '', place_object: '', street: '', postal_code: '', city: '', district: '', alarmed_by: '' })
const alarmAt = ref('')
const endedAt = ref('')

watch(() => props.operation.id, () => {
  for (const { key } of TEXT) form[key] = props.operation[key]
  alarmAt.value = toLocalInput(props.operation.alarm_at)
  endedAt.value = toLocalInput(props.operation.ended_at)
}, { immediate: true })

async function save() {
  const saved = await store.update({ ...form, alarm_at: fromLocalInput(alarmAt.value) ?? props.operation.alarm_at, ended_at: fromLocalInput(endedAt.value) })
  if (saved) toast.add({ severity: 'success', summary: 'Einsatzdaten gespeichert', life: 2500 })
}
</script>

<style scoped src="./operationCards.css"></style>
<style scoped>
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(14rem, 100%), 1fr)); gap: var(--jf-space-1-5); }
.actions { grid-column: 1 / -1; }
</style>
