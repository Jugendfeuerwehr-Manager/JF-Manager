<template>
  <section class="card" aria-labelledby="op-vehicles">
    <h2 id="op-vehicles">Fahrzeugberichte</h2>
    <p v-if="!vehicles.length" class="muted">Noch kein Fahrzeug eingetragen.</p>
    <div v-else class="vehicles">
      <article v-for="vehicle in vehicles" :key="vehicle.id" class="vehicle">
        <div class="row row--between">
          <h3>{{ vehicle.vehicle_ref.name }}</h3>
          <Button v-if="editable && !vehicle.people_count" icon="pi pi-times" text rounded severity="secondary" :aria-label="`${vehicle.vehicle_ref.name} entfernen`" @click="store.removeLine('vehicles', vehicle.id)" />
        </div>
        <p class="muted">{{ describe(vehicle) }}</p>
        <StatusBadge v-bind="STATUS[vehicle.report_status]" />
        <div class="row">
          <Button
            v-if="mayWrite" :label="vehicle.report_status === 'none' ? 'Bericht schreiben' : 'Bericht öffnen'" severity="secondary" outlined
            @click="router.push({ name: 'vehicle-report', params: { id: String(operationId), line: String(vehicle.id) } })"
          />
          <Button
            v-if="mayRemind && vehicle.report_status !== 'submitted'" label="Fahrzeugführung erinnern" text :disabled="!vehicle.may_remind"
            :title="vehicle.may_remind ? undefined : 'Die letzte Erinnerung ist weniger als eine Stunde her.'" @click="remind(vehicle)"
          />
        </div>
      </article>
    </div>
    <form v-if="editable && store.vehicleOptions.length" class="row" @submit.prevent="add">
      <Select v-model="picked" :options="options" option-label="label" option-value="id" placeholder="Fahrzeug hinzufügen" aria-label="Fahrzeug hinzufügen" filter class="grow" />
      <Button type="submit" label="Hinzufügen" severity="secondary" outlined :disabled="!picked || store.busy" />
    </form>
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import Button from 'primevue/button'
import Select from 'primevue/select'
import { useToast } from 'primevue/usetoast'
import StatusBadge, { type StatusSeverity } from '@/components/common/StatusBadge.vue'
import { useOperationsStore } from '@/stores/operations'
import type { OperationVehicle } from '@/types/operations'
import { toClock } from '@/utils/operationTime'

defineProps<{ operationId: number; vehicles: OperationVehicle[]; editable: boolean; mayWrite: boolean; mayRemind: boolean }>()
const router = useRouter()
const toast = useToast()
const store = useOperationsStore()
const picked = ref<number | null>(null)
const options = computed(() => store.vehicleOptions.map((vehicle) => ({ id: vehicle.id, label: [vehicle.name, vehicle.plate].filter(Boolean).join(' · ') })))

const STATUS: Record<OperationVehicle['report_status'], { label: string; severity: StatusSeverity }> = {
  none: { label: 'noch ohne Bericht', severity: 'warning' },
  draft: { label: 'in Arbeit', severity: 'info' },
  submitted: { label: 'liegt vor', severity: 'success' },
}

function describe(vehicle: OperationVehicle) {
  const crew = vehicle.people_count === 1 ? '1 Kraft' : `${vehicle.people_count} Kräfte`
  const span = [vehicle.departed_at, vehicle.returned_at].map(toClock)
  const times = span[0] && span[1] ? `${span[0]} bis ${span[1]}` : span[0] ? `ausgerückt ${span[0]}` : ''
  return [crew, times, vehicle.respiratory_count ? `${vehicle.respiratory_count} × Atemschutz` : ''].filter(Boolean).join(', ')
}
async function add() {
  if (await store.addLine('vehicles', { vehicle: picked.value })) picked.value = null
}
async function remind(vehicle: OperationVehicle) {
  if (await store.remind(vehicle.id)) toast.add({ severity: 'success', summary: `Erinnerung für ${vehicle.vehicle_ref.name} verschickt`, life: 3000 })
}
</script>

<style scoped src="./operationCards.css"></style>
<style scoped>
.vehicles { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(17rem, 100%), 1fr)); gap: var(--jf-space-1-5); }
.vehicle { display: grid; gap: var(--jf-space-1); align-content: start; justify-items: start; padding: var(--jf-space-2); border-radius: var(--jf-radius-md); background: var(--jf-color-ground); }
.vehicle > .row--between { width: 100%; }
.vehicle h3 { font-size: var(--jf-text-md); }
</style>
