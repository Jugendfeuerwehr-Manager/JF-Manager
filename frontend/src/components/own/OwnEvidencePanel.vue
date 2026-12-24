<template>
  <StateView v-if="store.loading && !store.data" kind="loading" />
  <StateView v-else-if="store.loadError" :kind="stateForError(store.loadError)" @retry="store.fetchOwn(portal)" />
  <div v-else-if="store.data" class="page">
    <template v-for="row in store.data.functions" :key="row.id">
      <section v-if="row.state !== 'ready'" class="notice" :class="`notice--${row.state}`">
        <h2>{{ row.state === 'missing' ? `Derzeit nicht einsetzbar: ${row.name}` : `Läuft bald ab: ${row.name}` }}</h2>
        <p v-for="cell in open(row)" :key="cell.id">{{ cell.name }} {{ cellSentence(cell) }}.</p>
      </section>
      <section class="card">
        <h2>{{ row.name }}: das brauchst du</h2>
        <ul class="list">
          <li v-for="cell in row.evidence" :key="cell.id">
            <span><strong>{{ cell.name }}</strong><small v-if="cell.is_medical" class="muted">Gesundheitsangabe, nur für Berechtigte sichtbar</small></span>
            <StatusBadge :label="badge(cell)" :severity="cellSeverity[cell.state]" />
          </li>
        </ul>
      </section>
    </template>

    <section v-if="store.data.courses.length" class="card">
      <h2>Nächster passender Termin</h2>
      <ul class="list">
        <li v-for="course in store.data.courses" :key="course.id">
          <span><strong>{{ course.title }}, {{ formatDay(course.date) }}, {{ course.start_time.slice(0, 5) }} Uhr</strong>
            <small class="muted">{{ [course.type, course.place, course.limited ? `noch ${course.free_places} Plätze` : ''].filter(Boolean).join(', ') }}</small></span>
          <router-link :to="portal ? `/portal/termine/${course.id}` : '/ich/dienste'" class="link">{{ course.may_register ? 'Zur Anmeldung' : 'Ansehen' }}</router-link>
        </li>
      </ul>
    </section>

    <section class="card">
      <h2>Alle Nachweise</h2>
      <ul v-if="store.data.evidence.length" class="list">
        <li v-for="cell in store.data.evidence" :key="cell.id">
          <span><strong>{{ cell.name }}</strong><small class="muted">erworben am {{ formatDay(cell.acquired) }}</small></span>
          <StatusBadge :label="badge(cell)" :severity="cellSeverity[cell.state]" />
        </li>
      </ul>
      <p v-else class="muted">Noch keine Nachweise eingetragen.</p>
    </section>

    <section v-if="store.data.submissions.length" class="card">
      <h2>Eingereicht</h2>
      <ul class="list">
        <li v-for="row in store.data.submissions" :key="row.id">
          <span><strong>{{ row.name }}</strong><small class="muted">{{ row.reason || `eingereicht am ${formatDay(row.submitted_at)}` }}</small></span>
          <StatusBadge :label="SUBMISSION[row.status].label" :severity="SUBMISSION[row.status].severity" />
        </li>
      </ul>
    </section>

    <section class="card">
      <h2>Nachweis einreichen</h2>
      <p class="muted">Fotografiere die Urkunde oder wähle eine PDF-Datei. Sie zählt, sobald jemand sie geprüft hat.</p>
      <form class="form" @submit.prevent="send">
        <label class="field" for="hand-in-type">Qualifikation<Select v-model="type" input-id="hand-in-type" :options="store.data.types" option-label="name" option-value="id" filter placeholder="Auswählen" /></label>
        <label class="field">Erworben am<InputText v-model="acquired" type="date" :max="today" required /></label>
        <input ref="picker" type="file" accept="image/jpeg,image/png,image/webp,application/pdf" class="sr-only" tabindex="-1" aria-label="Foto oder PDF" @change="pick" />
        <Button type="button" :label="file ? file.name : 'Foto oder PDF wählen'" icon="pi pi-camera" severity="secondary" outlined class="file" @click="picker?.click()" />
        <p v-if="store.error" class="error" role="alert">{{ store.error }}</p>
        <p v-if="sent" class="muted" role="status">Gesendet. Du bekommst Bescheid, sobald der Nachweis geprüft ist.</p>
        <Button type="submit" label="Einreichen" :disabled="!type || !acquired || !file" :loading="store.sending" />
      </form>
    </section>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Select from 'primevue/select'
import StateView, { stateForError } from '@/components/common/StateView.vue'
import StatusBadge, { type StatusSeverity } from '@/components/common/StatusBadge.vue'
import { useOwnEvidenceStore } from '@/stores/ownEvidence'
import type { EvidenceCell, OwnEvidence } from '@/types/readiness'
import { toIsoDate } from '@/utils/calendarLayout'
import { formatDay } from '@/utils/equipmentDue'
import { cellSentence, cellSeverity } from '@/utils/evidence'

const props = defineProps<{ portal?: boolean }>()
const store = useOwnEvidenceStore()
const today = toIsoDate(new Date())
const type = ref<number | null>(null)
const acquired = ref('')
const file = ref<File | null>(null)
const picker = ref<HTMLInputElement | null>(null)
const sent = ref(false)
const SUBMISSION: Record<'open' | 'accepted' | 'rejected', { label: string; severity: StatusSeverity }> = {
  open: { label: 'Wird geprüft', severity: 'info' }, accepted: { label: 'Übernommen', severity: 'success' }, rejected: { label: 'Abgelehnt', severity: 'danger' },
}

const open = (row: OwnEvidence['functions'][number]) =>
  row.evidence.filter((cell) => (row.state === 'missing' ? !['valid', 'soon'].includes(cell.state) : cell.state === 'soon'))
function badge(cell: EvidenceCell) {
  if (cell.state === 'missing') return 'fehlt'
  if (cell.state === 'expired') return 'abgelaufen'
  return cell.until ? `${cell.state === 'future' ? 'ab' : 'bis'} ${formatDay(cell.until)}` : 'vorhanden'
}
function pick(event: Event) {
  file.value = (event.target as HTMLInputElement).files?.[0] ?? null
  sent.value = false
}
async function send() {
  if (!(await store.handIn(type.value!, acquired.value, file.value!))) return
  sent.value = true
  type.value = file.value = null
  acquired.value = ''
  if (picker.value) picker.value.value = ''
}
onMounted(() => store.fetchOwn(props.portal))
</script>

<style scoped>
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
.page { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-2); max-width: 46rem; }
.card, .notice { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-1); padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
.notice--missing { border-color: var(--jf-color-danger); background: var(--jf-color-danger-surface); }
.notice--missing h2 { color: var(--jf-color-danger); }
.notice--soon { border-color: var(--jf-color-warning); background: var(--jf-color-warning-surface); }
.notice--soon h2 { color: var(--jf-color-warning); }
h2 { margin: 0; font-size: var(--jf-text-md); }
p { margin: 0; }
.list { list-style: none; margin: 0; padding: 0; }
.list li { display: flex; align-items: center; justify-content: space-between; gap: var(--jf-space-1-5); min-height: 3.5rem; padding: var(--jf-space-1) 0; border-top: 1px solid var(--jf-color-border); font-size: var(--jf-text-sm); }
.list li > span:first-child { display: grid; min-width: 0; }
.muted { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.link { flex: none; display: inline-flex; align-items: center; min-height: var(--jf-touch-target); color: var(--jf-color-primary); font-weight: var(--jf-weight-semibold); }
.form { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-1-5); }
.form :deep(.p-button) { min-height: 3rem; }
.file :deep(.p-button-label) { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.field { display: grid; gap: var(--jf-space-0-5); min-width: 0; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.error { color: var(--jf-color-danger); font-size: var(--jf-text-sm); }
</style>
