<template>
  <div class="operation-page">
    <StateView v-if="store.loading" kind="loading" />
    <StateView v-else-if="store.loadError" :kind="stateForError(store.loadError)" @retry="load" />
    <template v-else-if="operation">
      <OverviewHeader
        :title="operation.keyword || operation.kind || 'Einsatz'" eyebrow="Einsatzdienst" :back-to="{ name: 'operations' }" back-label="Einsätze"
        :subtitle="[[operation.place_object, operation.street, operation.city].filter(Boolean).join(', '), `Alarm ${formatTime(operation.alarm_at)} Uhr`].filter(Boolean).join(' · ')"
      >
        <template #badge><StatusBadge :label="store.locked ? 'abgeschlossen' : 'läuft'" :severity="store.locked ? 'success' : 'warning'" /></template>
        <template #actions>
          <Button v-if="operation.may.finalize" label="Kostenersatz (CSV)" icon="pi pi-download" severity="secondary" text @click="store.exportCosts" />
          <Button v-if="operation.may.change" label="Einsatzbestätigung" icon="pi pi-envelope" severity="secondary" outlined @click="confirmations = true" />
          <Button v-if="mayReportAccident" label="Unfall melden" icon="pi pi-heart" severity="secondary" outlined @click="router.push({ name: 'accident-new', query: { einsatz: String(operation.id) } })" />
          <Button label="Drucken" icon="pi pi-print" severity="secondary" outlined @click="router.push({ name: 'operation-print', params: { id: String(operation.id) } })" />
        </template>
      </OverviewHeader>
      <Message v-if="store.error" severity="error" :closable="false">{{ store.error }}</Message>
      <label v-if="store.locked && operation.may.finalize" class="reason">Der Einsatz ist abgeschlossen. Trage zuerst eine Begründung ein, dann sind Änderungen möglich.
        <InputText v-model="store.reason" maxlength="200" placeholder="z. B. Uhrzeit laut Leitstelle berichtigt" />
      </label>
      <OperationVehiclesCard
        :operation-id="operation.id" :vehicles="operation.vehicles" :editable="editable" :may-write="operation.may.vehicle_report" :may-remind="operation.may.change && !store.locked"
      />
      <OperationPeopleCard :operation="operation" :editable="editable" />
      <div class="columns">
        <TotalReportEditor v-if="store.report" ref="editor" :report="store.report" :editable="editable" />
        <div class="side">
          <section v-if="editable && store.report?.text_blocks.length" class="card" aria-labelledby="op-blocks">
            <h2 id="op-blocks">Textbausteine</h2>
            <p class="muted">Antippen fügt den Baustein am Ende ein. Ort, Zeiten und Fahrzeuge setzt der JF Manager ein.</p>
            <button v-for="block in store.report.text_blocks" :key="block.id" type="button" class="block" @click="editor?.append(block.text)">
              <strong>{{ block.title }}</strong><span class="muted">{{ block.text }}</span>
            </button>
          </section>
          <OperationClosingCard :operation="operation" />
        </div>
      </div>
      <OperationBasicsCard :operation="operation" :editable="editable" />
      <OperationLogCards :operation="operation" :editable="editable" />
      <ConfirmationsDialog v-if="confirmations" v-model:visible="confirmations" :operation="operation" />
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import { formatTime } from '@/api/operations'
import StateView, { stateForError } from '@/components/common/StateView.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import ConfirmationsDialog from '@/components/operations/organisms/ConfirmationsDialog.vue'
import OperationBasicsCard from '@/components/operations/organisms/OperationBasicsCard.vue'
import OperationClosingCard from '@/components/operations/organisms/OperationClosingCard.vue'
import OperationLogCards from '@/components/operations/organisms/OperationLogCards.vue'
import OperationPeopleCard from '@/components/operations/organisms/OperationPeopleCard.vue'
import OperationVehiclesCard from '@/components/operations/organisms/OperationVehiclesCard.vue'
import TotalReportEditor from '@/components/operations/organisms/TotalReportEditor.vue'
import { useAccidentReporting } from '@/composables/useAccidentReporting'
import { useOperationsStore } from '@/stores/operations'

const route = useRoute()
const router = useRouter()
const store = useOperationsStore()
const { mayReportAccident } = useAccidentReporting()
const confirmations = ref(false)
const editor = ref<InstanceType<typeof TotalReportEditor> | null>(null)
const operation = computed(() => store.current)
const editable = computed(() => store.editable && (!store.locked || Boolean(store.reason.trim())))

const load = () => store.open(Number(route.params.id))
watch(() => route.params.id, (id) => { if (id && route.name === 'operation-detail') void load() })
onMounted(load)
</script>

<style scoped src="../../components/operations/organisms/operationCards.css"></style>
<style scoped>
.operation-page { display: grid; grid-template-columns: minmax(0, 1fr); gap: 1.25rem; }
.operation-page :deep(.overview-header) { margin-bottom: 0; }
.columns { display: grid; gap: 1.25rem; align-items: start; }
.side { display: grid; gap: 1.25rem; min-width: 0; }
.reason { display: grid; gap: var(--jf-space-0-5); padding: var(--jf-space-1-5) var(--jf-space-2); border-radius: var(--jf-radius-lg); background: var(--jf-color-warning-surface); color: var(--jf-color-warning); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.block { display: grid; gap: 2px; width: 100%; min-height: var(--jf-touch-target); padding: var(--jf-space-1-5) 0.875rem; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); text-align: left; cursor: pointer; }
.block:hover { background: var(--surface-hover); }
.block:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
@media (min-width: 1100px) { .columns { grid-template-columns: minmax(0, 1.6fr) minmax(18rem, 1fr); } }
</style>
