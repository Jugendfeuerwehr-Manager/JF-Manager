<template>
  <div class="print-page">
    <div class="no-print toolbar">
      <RouterLink :to="{ name: 'operation-detail', params: { id: String(route.params.id) } }">‹ Zurück zum Einsatz</RouterLink>
      <Button label="Drucken" icon="pi pi-print" @click="print" />
    </div>
    <StateView v-if="store.loading" kind="loading" />
    <StateView v-else-if="store.loadError" :kind="stateForError(store.loadError)" @retry="load" />
    <article v-else-if="operation" class="sheet">
      <h1>Einsatzbericht {{ operation.keyword || operation.kind }}</h1>
      <p v-if="operation.status === 'open'"><strong>Entwurf:</strong> Der Einsatz ist noch nicht abgeschlossen.</p>
      <dl>
        <div v-for="fact in facts" :key="fact.label"><dt>{{ fact.label }}</dt><dd>{{ fact.value }}</dd></div>
      </dl>
      <h2>Bericht</h2>
      <p class="text">{{ operation.report || 'Noch kein Text.' }}</p>
      <template v-if="operation.vehicles.length">
        <h2>Fahrzeuge</h2>
        <table>
          <thead><tr><th>Fahrzeug</th><th>Ausgerückt</th><th>Eingetroffen</th><th>Abgerückt</th><th>Eingerückt</th><th>km</th></tr></thead>
          <tbody>
            <tr v-for="line in operation.vehicles" :key="line.id">
              <td>{{ line.vehicle_ref.name }}</td><td>{{ toClock(line.departed_at) }}</td><td>{{ toClock(line.arrived_at) }}</td><td>{{ toClock(line.left_at) }}</td><td>{{ toClock(line.returned_at) }}</td><td>{{ line.kilometres?.replace('.', ',') }}</td>
            </tr>
          </tbody>
        </table>
      </template>
      <template v-if="operation.people.length">
        <h2>Kräfte ({{ operation.people_count }})</h2>
        <table>
          <thead><tr><th>Name</th><th>Fahrzeug oder Ort</th><th>Aufgabe</th><th>Atemschutz</th></tr></thead>
          <tbody>
            <tr v-for="person in operation.people" :key="person.id">
              <td>{{ person.member_name }}</td><td>{{ person.vehicle_ref?.name ?? PLACES[person.place] }}</td><td>{{ person.task }}</td><td>{{ respiratoryOf(person) }}</td>
            </tr>
          </tbody>
        </table>
      </template>
      <template v-if="operation.units.length">
        <h2>Fremde Einheiten</h2>
        <ul><li v-for="unit in operation.units" :key="unit.id">{{ unit.name }}, Stärke {{ unit.leaders }}/{{ unit.crew }}</li></ul>
      </template>
      <p class="sign">Einsatzleitung: ______________________________</p>
    </article>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import Button from 'primevue/button'
import { formatTime } from '@/api/operations'
import StateView, { stateForError } from '@/components/common/StateView.vue'
import { useOperationsStore } from '@/stores/operations'
import type { OperationPerson, OperationPlace } from '@/types/operations'
import { toClock } from '@/utils/operationTime'

const PLACES: Record<OperationPlace, string> = { vehicle: '', control: 'Funkzentrale', station: 'Gerätehaus', scene: 'Einsatzstelle' }
const route = useRoute()
const store = useOperationsStore()
const operation = computed(() => store.current)
const facts = computed(() => {
  const op = operation.value
  if (!op) return []
  return [
    { label: 'Einsatznummer', value: op.number },
    { label: 'Einsatzart', value: op.kind },
    { label: 'Einsatzort', value: [op.place_object, op.street, [op.postal_code, op.city].filter(Boolean).join(' '), op.district].filter(Boolean).join(', ') },
    { label: 'Alarm', value: formatTime(op.alarm_at) },
    { label: 'Ende', value: formatTime(op.ended_at) },
    { label: 'Einsatzleitung', value: op.leader_name },
    { label: 'Lage', value: op.situation },
    { label: 'Ursache', value: op.cause },
    { label: 'Gerettete Personen', value: op.rescued_people === null ? '' : String(op.rescued_people) },
    { label: 'Verletzte', value: op.injured_people === null ? '' : String(op.injured_people) },
  ].filter((fact) => fact.value)
})
function respiratoryOf(person: OperationPerson) {
  if (!person.respiratory) return ''
  return [person.respiratory_minutes === null ? '' : `${person.respiratory_minutes} min`, person.confirmed_at ? 'bestätigt' : 'nicht bestätigt'].filter(Boolean).join(', ')
}
const print = () => window.print()
const load = () => store.open(Number(route.params.id))
onMounted(load)
</script>

<style scoped>
.print-page { display: grid; gap: var(--jf-space-2); }
.toolbar { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--jf-space-1); }
.toolbar a { display: inline-flex; align-items: center; min-height: var(--jf-touch-target); color: var(--jf-color-primary); }
.sheet { max-width: 50rem; padding: var(--jf-space-3); background: var(--p-surface-0); color: var(--p-surface-950); font-size: 0.875rem; line-height: 1.5; overflow-x: auto; }
h1 { margin: 0 0 var(--jf-space-1); font-size: 1.375rem; }
h2 { margin: var(--jf-space-2) 0 var(--jf-space-0-5); font-size: 1rem; }
dl { display: grid; gap: 2px; margin: 0; }
dl div { display: grid; grid-template-columns: 10rem 1fr; }
dt { color: var(--p-surface-700); }
dd { margin: 0; }
.text { white-space: pre-wrap; }
table { width: 100%; border-collapse: collapse; }
th, td { padding: 4px 6px; border: 1px solid var(--p-surface-400); text-align: left; }
tr { break-inside: avoid; }
.sign { margin-top: 3rem; }
@media print { .no-print { display: none; } .sheet { max-width: none; padding: 0; } }
</style>
