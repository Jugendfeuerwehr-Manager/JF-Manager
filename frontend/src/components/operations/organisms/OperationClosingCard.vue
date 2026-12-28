<template>
  <section class="card" aria-labelledby="op-close">
    <h2 id="op-close">{{ operation.status === 'finalized' ? 'Abschluss' : 'Vor dem Abschluss' }}</h2>
    <ul v-if="uses.length" class="lines">
      <li v-for="use in uses" :key="use.id">
        <span>Atemschutz {{ use.member_name }}<span class="muted"> · {{ describe(use) }}</span></span>
        <StatusBadge v-if="use.confirmed_at" label="bestätigt" severity="success" />
        <Button v-else-if="operation.may.finalize" label="Bestätigen" severity="secondary" outlined :disabled="store.busy" :aria-label="`Atemschutz ${use.member_name} bestätigen`" @click="store.confirmRespiratory([use.id])" />
        <StatusBadge v-else label="offen" severity="warning" />
      </li>
    </ul>
    <p v-if="operation.status === 'finalized'" class="muted">Abgeschlossen am {{ formatTime(operation.finalized_at) }}. Änderungen brauchen eine Begründung und stehen hier.</p>
    <ul v-if="operation.changes.length" class="lines">
      <li v-for="entry in operation.changes" :key="entry.at"><span>{{ entry.reason }}<span class="muted"> · {{ formatTime(entry.at) }}, {{ entry.fields.join(', ') }}</span></span></li>
    </ul>
    <template v-if="operation.status === 'open'">
      <p v-if="waiting" class="muted">Bestätige zuerst {{ waiting === 1 ? 'den offenen Atemschutzeintrag' : `die ${waiting} offenen Atemschutzeinträge einzeln` }}.</p>
      <p v-if="missingReports.length" class="muted">Ohne Bericht: {{ missingReports.join(', ') }}. Du kannst trotzdem abschließen, der Bericht lässt sich mit Begründung nachreichen.</p>
      <Button v-if="operation.may.finalize" label="Einsatz abschließen" icon="pi pi-lock" :disabled="waiting > 0" :loading="store.busy" @click="ask" />
      <p v-else class="muted">Den Einsatz schließt die Einsatzleitung ab.</p>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import Button from 'primevue/button'
import { useConfirm } from 'primevue/useconfirm'
import { useToast } from 'primevue/usetoast'
import { formatTime } from '@/api/operations'
import StatusBadge from '@/components/common/StatusBadge.vue'
import { useOperationsStore } from '@/stores/operations'
import type { Operation, OperationPerson } from '@/types/operations'

const props = defineProps<{ operation: Operation }>()
const store = useOperationsStore()
const confirm = useConfirm()
const toast = useToast()
const uses = computed(() => props.operation.people.filter((person) => person.respiratory))
const waiting = computed(() => uses.value.filter((use) => !use.confirmed_at).length)
const missingReports = computed(() => props.operation.vehicles.filter((vehicle) => vehicle.report_status !== 'submitted').map((vehicle) => vehicle.vehicle_ref.name))

function describe(use: OperationPerson) {
  const pressure = use.pressure_start !== null && use.pressure_end !== null ? `${use.pressure_start} auf ${use.pressure_end} bar` : ''
  const devices = [use.apparatus_ref, use.mask_ref].map((asset) => asset?.name).filter(Boolean).join(', ')
  return [use.respiratory_minutes === null ? 'ohne Zeit' : `${use.respiratory_minutes} Minuten`, pressure, devices].filter(Boolean).join(' · ')
}
function ask() {
  confirm.require({
    header: 'Einsatz abschließen?',
    message: 'Danach sind Änderungen nur mit Begründung möglich. Benutzte Geräte kommen auf die Prüfliste.',
    acceptLabel: 'Abschließen',
    rejectLabel: 'Abbrechen',
    accept: async () => {
      if (!(await store.finalize())) return
      const checks = store.current?.checks_requested
      toast.add({ severity: 'success', summary: 'Einsatz abgeschlossen', detail: checks ? `${checks} Geräte stehen auf der Prüfliste.` : undefined, life: 4000 })
    },
  })
}
</script>

<style scoped src="./operationCards.css"></style>
