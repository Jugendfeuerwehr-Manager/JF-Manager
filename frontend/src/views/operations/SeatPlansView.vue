<template>
  <div class="seat-plans">
    <OperationsAreaHeader active="seats">
      <template v-if="owners.length" #actions><Button label="Neuer Sitzplan" icon="pi pi-plus" @click="edit({})" /></template>
    </OperationsAreaHeader>
    <Message v-if="store.error && !dialog" severity="error" :closable="false">{{ store.error }}</Message>
    <StateView v-if="store.loading && !store.options.presets.length" kind="loading" />
    <StateView v-else-if="store.loadError" :kind="stateForError(store.loadError)" @retry="store.fetchAll()" />
    <template v-else>
      <section class="card" aria-labelledby="vehicles-title">
        <div>
          <h2 id="vehicles-title">Fahrzeuge</h2>
          <p class="muted">Ohne eigenen Sitzplan richtet sich das Tablet nach der Besatzung in den Stammdaten des Fahrzeugs.</p>
        </div>
        <p v-if="!store.options.vehicles.length">Keine Fahrzeuge vorhanden. Fahrzeuge legst du in der Werkstatt an.</p>
        <ul v-else class="lines">
          <li v-for="vehicle in store.options.vehicles" :key="vehicle.id" class="vehicle">
            <span class="grow"><strong>{{ vehicle.name }}</strong><br><span class="muted">{{ [vehicle.number, `${vehicle.seat_count} Plätze`].filter(Boolean).join(' · ') }}</span></span>
            <Select
              :model-value="vehicle.plan ?? AUTOMATIC" :options="plansFor(vehicle)" option-label="name" option-value="id"
              :aria-label="`Sitzplan für ${vehicle.name}`" :disabled="store.busy" class="choice" @update:model-value="assign(vehicle.id, $event)"
            />
          </li>
        </ul>
      </section>
      <section class="card" aria-labelledby="plans-title">
        <div>
          <h2 id="plans-title">Sitzpläne</h2>
          <p class="muted">Ein Sitzplan kann für mehrere Fahrzeuge gelten. Änderungen wirken auf neue und offene Fahrzeugberichte.</p>
        </div>
        <p v-if="!store.plans.length">Noch kein eigener Sitzplan. „Neuer Sitzplan“ startet mit einer Vorlage, zum Beispiel Löschgruppenfahrzeug.</p>
        <ul v-else class="lines">
          <li v-for="plan in store.plans" :key="plan.id">
            <span><strong>{{ plan.name }}</strong><br><span class="muted">{{ plan.seats.length }} Plätze · {{ ownerName(plan.department) }} · {{ plan.vehicle_count === 1 ? '1 Fahrzeug' : `${plan.vehicle_count} Fahrzeuge` }}</span></span>
            <Button v-if="owners.some((entry) => entry.id === plan.department)" icon="pi pi-pencil" text rounded severity="secondary" :aria-label="`${plan.name} bearbeiten`" @click="edit(plan)" />
          </li>
        </ul>
      </section>
    </template>
    <SeatPlanDialog v-if="dialog" v-model:visible="dialog" :plan="current" :owners="owners" />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import Button from 'primevue/button'
import Message from 'primevue/message'
import Select from 'primevue/select'
import StateView, { stateForError } from '@/components/common/StateView.vue'
import OperationsAreaHeader from '@/components/operations/organisms/OperationsAreaHeader.vue'
import SeatPlanDialog from '@/components/operations/organisms/SeatPlanDialog.vue'
import { useSeatPlansStore } from '@/stores/seatPlans'
import type { SeatPlan, SeatPlanVehicle } from '@/types/operations'

// A select cannot tell `null` from "nothing chosen"
const AUTOMATIC = 0
const store = useSeatPlansStore()
const dialog = ref(false)
const current = ref<Partial<SeatPlan>>({})
const owners = computed(() => [
  ...store.options.departments.map((department) => ({ id: department.id as number | null, key: department.id, name: department.name })),
  ...(store.options.organization ? [{ id: null, key: 0, name: 'Alle Abteilungen (Organisation)' }] : []),
])
const ownerName = (id: number | null) => (id === null ? 'Organisation' : (store.options.departments.find((department) => department.id === id)?.name ?? 'andere Abteilung'))
const plansFor = (vehicle: SeatPlanVehicle) => [
  { id: AUTOMATIC, name: 'Automatisch nach Besatzung' },
  ...store.plans.filter((plan) => plan.id === vehicle.plan || plan.department === null || vehicle.department === null || plan.department === vehicle.department),
]
const assign = (vehicle: number, plan: number) => store.assign(vehicle, plan === AUTOMATIC ? null : plan)
function edit(plan: Partial<SeatPlan>) {
  store.error = null
  current.value = plan
  dialog.value = true
}
onMounted(() => store.fetchAll())
</script>

<style scoped src="../../components/operations/organisms/operationCards.css"></style>
<style scoped>
.seat-plans { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-2); }
.lines .vehicle { flex-wrap: wrap; }
.choice { flex: 0 1 20rem; min-width: min(100%, 14rem); }
</style>
