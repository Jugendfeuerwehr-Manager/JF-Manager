<template>
  <Dialog v-model:visible="visible" modal header="Einsatzbestätigung" :style="{ width: 'min(52rem, 96vw)' }">
    <StateView v-if="store.loading" kind="loading" />
    <StateView v-else-if="store.loadError" :kind="stateForError(store.loadError)" @retry="load" />
    <p v-else-if="!rows.length">In diesem Einsatz ist noch niemand eingetragen. Die Namen kommen aus den Fahrzeugberichten und den Kräften im Gerätehaus.</p>
    <div v-else class="form">
      <p class="muted">Für den Arbeitgeber: von wann bis wann jemand im Einsatz war und bis wann nicht arbeitsfähig. Die Zeiten stammen aus dem Einsatz, Änderungen gelten nur für die Bestätigung.</p>
      <div class="settings">
        <label class="field">Aufschlag nach dem Ende
          <InputNumber v-model="extra" :min="0" :max="1440" suffix=" Minuten" />
        </label>
        <label v-if="templates.length > 1" class="field">Vorlage
          <Select v-model="template" :options="templates" option-label="name" option-value="id" />
        </label>
      </div>
      <label class="check"><Checkbox :model-value="allChosen" binary @update:model-value="chooseAll" /> Alle auswählen ({{ chosen.length }} von {{ rows.length }})</label>
      <ul class="people">
        <li v-for="row in rows" :key="row.person.member" class="person">
          <label class="check name"><Checkbox v-model="row.chosen" binary /> <strong>{{ row.person.name }}</strong></label>
          <span class="badges">
            <StatusBadge v-if="!row.person.has_email" label="keine E-Mail-Adresse" severity="warning" />
            <StatusBadge v-if="state(row)" v-bind="state(row)!" />
          </span>
          <div class="times">
            <label class="field">Beginn<InputText v-model="row.start" type="datetime-local" /></label>
            <label class="field">Ende<InputText v-model="row.end" type="datetime-local" :invalid="row.chosen && !row.end" /></label>
            <span class="field">Nicht arbeitsfähig bis<strong class="until">{{ until(row) }}</strong></span>
          </div>
          <p v-if="row.person.last?.status === 'failed'" class="failed">{{ row.person.last.error }}</p>
        </li>
      </ul>
      <Message v-if="missingEnd" severity="warn" :closable="false">Bei {{ missingEnd }} fehlt das Ende. Trage es hier ein oder zuerst im Einsatz.</Message>
      <Message v-if="!store.options?.pdf_available" severity="info" :closable="false">Der Versand als PDF ist auf diesem Server nicht eingerichtet, dafür fehlt LibreOffice. Die Word-Datei gibt es trotzdem.</Message>
      <Message v-else-if="withoutEmail.length" severity="info" :closable="false">Ohne E-Mail-Adresse: {{ withoutEmail.join(', ') }}. Für sie nimmst du die Word-Datei.</Message>
      <Message v-if="store.error" severity="error" :closable="false">{{ store.error }}</Message>
    </div>
    <template v-if="rows.length" #footer>
      <div class="buttons">
        <Button label="Als Word herunterladen" icon="pi pi-file-word" severity="secondary" outlined :disabled="!chosen.length || !!missingEnd" :loading="store.downloading" @click="download" />
        <Button
          v-if="store.options?.pdf_available" :label="receivers.length === 1 ? 'An 1 Person senden (PDF)' : `An ${receivers.length} Personen senden (PDF)`" icon="pi pi-send"
          :disabled="!receivers.length || !!missingEnd || store.running" :loading="store.sending" @click="send"
        />
      </div>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import Dialog from 'primevue/dialog'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import { useToast } from 'primevue/usetoast'
import { formatTime, toLocalInput } from '@/api/operations'
import StateView, { stateForError } from '@/components/common/StateView.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import { useConfirmationsStore } from '@/stores/confirmations'
import type { ConfirmationPerson, ConfirmationRequest, Operation } from '@/types/operations'
import { toIsoDateLocal } from '@/utils/dateParsing'

interface Row { person: ConfirmationPerson; chosen: boolean; start: string; end: string }
/** A select cannot tell `null` from "nothing chosen". */
const BUILT_IN = 0
const REFRESH_MS = 3000

const props = defineProps<{ operation: Operation }>()
const visible = defineModel<boolean>('visible', { required: true })
const store = useConfirmationsStore()
const toast = useToast()
const rows = ref<Row[]>([])
const extra = ref<number | null>(60)
const template = ref(BUILT_IN)
const templates = computed(() => [...(store.options?.templates ?? []), { id: BUILT_IN, name: 'Mitgelieferte Vorlage' }])

async function load() {
  await store.open(props.operation.id)
  if (!store.options) return
  extra.value = store.options.extra_minutes
  template.value = templates.value[0]?.id ?? BUILT_IN
  rows.value = store.options.people.map((person) => ({
    person, chosen: person.last?.status !== 'sent', start: toLocalInput(person.started_at), end: toLocalInput(person.ended_at),
  }))
}
// Later answers only bring the state of the sending; what was typed stays.
watch(() => store.options, (options) => {
  for (const row of rows.value) row.person = options?.people.find((person) => person.member === row.person.member) ?? row.person
})

const chosen = computed(() => rows.value.filter((row) => row.chosen))
const receivers = computed(() => chosen.value.filter((row) => row.person.has_email))
const withoutEmail = computed(() => chosen.value.filter((row) => !row.person.has_email).map((row) => row.person.name))
const missingEnd = computed(() => chosen.value.filter((row) => !row.end || !row.start).map((row) => row.person.name).join(', '))
const allChosen = computed(() => chosen.value.length === rows.value.length)
function chooseAll(value: boolean) {
  for (const row of rows.value) row.chosen = value
}

function until(row: Row) {
  if (!row.end) return '…'
  return formatTime(new Date(new Date(row.end).getTime() + (extra.value ?? 0) * 60_000).toISOString())
}
function state(row: Row) {
  const last = row.person.last
  if (!last) return null
  if (last.status === 'sent') return { label: `gesendet ${formatTime(last.sent_at)}`, severity: 'success' as const }
  if (last.status === 'failed') return { label: 'nicht gesendet', severity: 'danger' as const }
  return { label: 'wird gesendet', severity: 'info' as const }
}

/** Unchanged times stay out, so the server uses its own to the second. */
function request(list: Row[]): ConfirmationRequest {
  return {
    extra_minutes: extra.value ?? 0,
    template: template.value === BUILT_IN ? null : template.value,
    people: list.map(({ person, start, end }) => ({
      member: person.member,
      ...(start === toLocalInput(person.started_at) ? {} : { started_at: new Date(start).toISOString() }),
      ...(end === toLocalInput(person.ended_at) ? {} : { ended_at: new Date(end).toISOString() }),
    })),
  }
}
const download = () => store.download(props.operation.id, request(chosen.value), `Einsatzbestätigung ${toIsoDateLocal(new Date(props.operation.alarm_at))}.docx`)
async function send() {
  const list = receivers.value
  if (!(await store.send(props.operation.id, request(list)))) return
  for (const row of list) row.chosen = false
  toast.add({ severity: 'success', summary: 'Versand gestartet', detail: 'Der Stand steht neben dem Namen.', life: 4000 })
}

const timer = window.setInterval(() => { if (store.running) void store.refresh(props.operation.id) }, REFRESH_MS)
onBeforeUnmount(() => window.clearInterval(timer))
onMounted(load)
</script>

<style scoped src="./operationCards.css"></style>
<style scoped>
.form { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-1-5); }
.settings { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(14rem, 100%), 1fr)); gap: var(--jf-space-1-5); }
.check { display: flex; align-items: center; gap: var(--jf-space-1); min-height: var(--jf-touch-target); font-size: var(--jf-text-sm); cursor: pointer; }
.people { display: grid; margin: 0; padding: 0; list-style: none; }
.person { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 0 var(--jf-space-1); padding-block: var(--jf-space-1); border-top: 1px solid var(--jf-color-border); }
.name { flex: 1 1 12rem; min-width: 0; font-size: var(--jf-text-md); }
.badges { display: flex; flex-wrap: wrap; gap: var(--jf-space-0-5); }
.times { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(12.5rem, 100%), 1fr)); gap: var(--jf-space-1) var(--jf-space-1-5); flex: 1 1 100%; }
.buttons :deep(button) { min-height: var(--jf-touch-target); }
.until { display: flex; align-items: center; min-height: var(--jf-touch-target); }
.failed { flex: 1 1 100%; margin: var(--jf-space-0-5) 0 0; color: var(--jf-color-danger); font-size: var(--jf-text-sm); }
.buttons { padding-top: var(--jf-space-1-5); display: flex; flex-wrap: wrap; justify-content: flex-end; gap: var(--jf-space-1); }
</style>
