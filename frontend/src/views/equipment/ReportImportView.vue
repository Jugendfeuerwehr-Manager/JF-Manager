<template>
  <div class="report">
    <ol class="steps" aria-label="Schritte">
      <li :class="{ 'is-current': step === 'upload', 'is-done': step !== 'upload' }"><span>1</span>Bericht hochladen</li>
      <li :class="{ 'is-current': step === 'review', 'is-done': step === 'done' }"><span>2</span>Stücke prüfen und Ergebnisse setzen</li>
      <li :class="{ 'is-current': step === 'done' }"><span>3</span>Fertig</li>
    </ol>

    <!-- 1: Hochladen -->
    <section v-if="step === 'upload'" class="card upload" aria-labelledby="upload-title">
      <h2 id="upload-title">Prüfbericht übernehmen</h2>
      <p class="muted">
        Den PDF-Bericht des Dienstleisters hochladen. Der JF Manager sucht darin eure Barcodes und Inventarnummern und zeigt,
        welche Stücke geprüft wurden. Ihr setzt nur noch Prüfart und Ergebnis – der Bericht hängt danach an jeder Prüfung.
      </p>
      <label class="field">
        <span>Gerätegruppe des Berichts</span>
        <Select v-model="group" :options="groups" option-label="name" option-value="code" placeholder="Alle Gruppen" show-clear class="group-select" />
        <small class="muted">Begrenzt die Suche – vermeidet Zufallstreffer wie Postleitzahlen.</small>
      </label>
      <label
        class="drop"
        :class="{ 'drop--over': dragOver }"
        @dragover.prevent="dragOver = true"
        @dragleave="dragOver = false"
        @drop.prevent="onDrop"
      >
        <i class="pi pi-file-pdf" aria-hidden="true"></i>
        <span class="drop__title">{{ file ? file.name : 'PDF hierher ziehen oder auswählen' }}</span>
        <span class="muted">{{ file ? `${Math.round(file.size / 1024)} KB` : 'bis 10 MB' }}</span>
        <input type="file" accept="application/pdf,.pdf" class="sr-only" @change="onPick" />
      </label>
      <div class="buttons">
        <Button label="Bericht lesen" icon="pi pi-search" :disabled="!file" :loading="busy" @click="scan" />
      </div>
    </section>

    <!-- 2: Prüfen -->
    <template v-if="step === 'review' && report">
      <section class="card head" aria-label="Bericht">
        <div class="head__file">
          <i class="pi pi-file-pdf" aria-hidden="true"></i>
          <span class="head__name">{{ report.name }}</span>
          <Button label="PDF ansehen" icon="pi pi-external-link" text size="small" @click="openPdf" />
        </div>
        <div class="meta">
          <label class="field"><span>Prüfdatum</span><InputText v-model="date" type="date" required /></label>
          <label class="field"><span>Prüfstelle</span><InputText v-model="place" placeholder="z. B. Name des Dienstleisters" maxlength="100" /></label>
          <label class="check"><Checkbox v-model="markDefect" binary input-id="report-mark-defect" /><span>Stücke mit Mängeln auf „defekt“ setzen</span></label>
        </div>
        <p v-if="report.report_date && report.report_date === date" class="muted"><i class="pi pi-info-circle" aria-hidden="true"></i> Datum aus dem Bericht übernommen.</p>
      </section>

      <Message v-if="report.duplicate_of" severity="warn" :closable="false">
        Dieser Bericht wurde schon am {{ formatDay(report.duplicate_of.uploaded_at.slice(0, 10)) }} übernommen ({{ report.duplicate_of.count }} Prüfungen).
        Bitte nur fortfahren, wenn das Absicht ist.
      </Message>
      <Message v-if="!report.has_text" severity="warn" :closable="false">
        In diesem PDF steht kein lesbarer Text – vermutlich ein Scan. Bitte die Barcodes unten eingeben oder mit dem Handscanner scannen.
      </Message>

      <section class="card" aria-labelledby="found-title">
        <div class="section-head">
          <h2 id="found-title">{{ entries.length }} {{ entries.length === 1 ? 'Stück' : 'Stücke' }} erkannt</h2>
          <span class="muted">Falsche Treffer einfach abwählen.</span>
        </div>
        <InspectionBatchTable v-if="entries.length" v-model:entries="entries" />
        <p v-else class="muted">Noch kein Stück zugeordnet.</p>
      </section>

      <section class="card" aria-labelledby="unknown-title">
        <h2 id="unknown-title">Nicht zugeordnet</h2>
        <p v-if="!report.unknown.length" class="muted">Alle Codes im Bericht, die wie Barcodes aussehen, wurden gefunden.</p>
        <ul v-else class="unknown">
          <li v-for="item in report.unknown" :key="item.code">
            <span class="mono">{{ item.code }}</span>
            <span v-if="item.line" class="muted unknown__line">„{{ item.line }}“</span>
          </li>
        </ul>
        <p v-if="report.unknown.length" class="muted">Diese Codes gehören zu keinem Stück im JF Manager (oder zu einer anderen Gerätegruppe).</p>
        <form class="add" @submit.prevent="addCodes">
          <label class="field add__field">
            <span>Codes von Hand ergänzen</span>
            <InputText v-model="manual" placeholder="Barcode oder Inventarnummer, mehrere mit Leerzeichen" autocomplete="off" />
          </label>
          <Button type="submit" label="Zuordnen" severity="secondary" :disabled="!manual.trim()" :loading="matching" />
        </form>
      </section>

      <Message v-if="errors.length" severity="warn" :closable="false">
        {{ errors.length }} nicht erfasst: {{ errors.slice(0, 3).join('; ') }}<template v-if="errors.length > 3"> …</template>
      </Message>
      <div class="savebar">
        <Button label="Anderen Bericht" text severity="secondary" @click="reset" />
        <Button :label="`${items.length} ${items.length === 1 ? 'Eintrag' : 'Einträge'} speichern`" icon="pi pi-check" :disabled="!items.length || !date" :loading="busy" @click="save" />
      </div>
    </template>

    <!-- 3: Fertig -->
    <section v-if="step === 'done'" class="card done" aria-live="polite">
      <i class="pi pi-check-circle done__icon" aria-hidden="true"></i>
      <h2>{{ recorded }} Prüfungen erfasst</h2>
      <p class="muted">Der Bericht „{{ report?.name }}“ hängt an jeder Prüfung. Nächste Termine sind neu berechnet und gehen an MP-FEUER.</p>
      <div class="buttons">
        <Button label="Nächsten Bericht übernehmen" icon="pi pi-file-pdf" @click="reset" />
        <Button label="Zu den Prüffristen" severity="secondary" outlined @click="router.push({ name: 'equipment-due' })" />
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import { useToast } from 'primevue/usetoast'
import InspectionBatchTable from '@/components/equipment/InspectionBatchTable.vue'
import { equipmentApi } from '@/api/equipment'
import type { BatchEntry, EquipmentGroup, ReportScan } from '@/types/equipment'
import { getApiErrorMessage } from '@/utils/apiError'
import { formatDay } from '@/utils/equipmentDue'
import { entryFromReport, readyItems } from '@/utils/inspectionBatch'

const PLACE_KEY = 'jf-equipment-report-place'
const router = useRouter()
const toast = useToast()
const step = ref<'upload' | 'review' | 'done'>('upload')
const groups = ref<EquipmentGroup[]>([])
const group = ref<string | null>('KLD')
const file = ref<File | null>(null)
const dragOver = ref(false)
const busy = ref(false)
const matching = ref(false)
const report = ref<ReportScan | null>(null)
const entries = ref<BatchEntry[]>([])
const date = ref(new Date().toISOString().slice(0, 10))
const place = ref(readPlace())
const markDefect = ref(true)
const manual = ref('')
const errors = ref<string[]>([])
const recorded = ref(0)
const items = computed(() => readyItems(entries.value))

function readPlace() {
  try {
    return localStorage.getItem(PLACE_KEY) ?? ''
  } catch {
    return ''
  }
}
function rememberPlace(value: string) {
  try {
    localStorage.setItem(PLACE_KEY, value)
  } catch {
    /* ohne Speicher wird die Prüfstelle beim nächsten Mal neu eingegeben */
  }
}

function onPick(event: Event) {
  file.value = (event.target as HTMLInputElement).files?.[0] ?? null
}
function onDrop(event: DragEvent) {
  dragOver.value = false
  const dropped = event.dataTransfer?.files?.[0]
  if (dropped) file.value = dropped
}

function addMatches(scan: ReportScan) {
  const known = new Set(entries.value.map((e) => e.asset.id))
  for (const m of scan.matches) {
    if (known.has(m.asset.id)) continue
    entries.value.push(entryFromReport(m))
  }
}

async function scan() {
  if (!file.value) return
  busy.value = true
  try {
    const { data } = await equipmentApi.scanReport(file.value, group.value ?? undefined)
    report.value = data
    entries.value = []
    addMatches(data)
    if (data.report_date) date.value = data.report_date
    step.value = 'review'
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Bericht nicht gelesen', detail: getApiErrorMessage(error, 'Bitte eine PDF-Datei wählen.'), life: 5000 })
  } finally {
    busy.value = false
  }
}

async function addCodes() {
  if (!report.value) return
  matching.value = true
  try {
    const codes = manual.value.split(/[\s,;]+/).filter(Boolean)
    const { data } = await equipmentApi.matchReport(report.value.id, codes, group.value ?? undefined)
    const before = entries.value.length
    addMatches(data)
    const added = entries.value.length - before
    const notFound = data.unknown.map((u) => u.code)
    toast.add({
      severity: notFound.length ? 'warn' : 'success',
      summary: added ? `${added} Stück(e) ergänzt` : 'Nichts ergänzt',
      detail: notFound.length ? `Nicht gefunden: ${notFound.join(', ')}` : undefined,
      life: 4000,
    })
    manual.value = notFound.join(' ')
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht zugeordnet', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 5000 })
  } finally {
    matching.value = false
  }
}

async function openPdf() {
  if (!report.value) return
  const tab = window.open('', '_blank')
  const { data } = await equipmentApi.reportFile(report.value.id)
  const url = URL.createObjectURL(new Blob([data], { type: 'application/pdf' }))
  if (tab) tab.location.href = url
  else window.location.href = url
  setTimeout(() => URL.revokeObjectURL(url), 60_000)
}

async function save() {
  if (!report.value) return
  busy.value = true
  errors.value = []
  try {
    const { data } = await equipmentApi.recordReport(report.value.id, {
      date: date.value,
      place: place.value.trim(),
      mark_defect: markDefect.value,
      items: items.value,
    })
    rememberPlace(place.value.trim())
    const names = new Map(entries.value.map((e) => [e.asset.id, `${e.asset.name} ${e.asset.number}`.trim()]))
    errors.value = data.results.filter((r) => r.status === 'error').map((r) => `${names.get(r.asset) ?? r.asset}: ${r.error}`)
    recorded.value = data.recorded
    if (!errors.value.length) step.value = 'done'
    else entries.value = entries.value.filter((e) => data.results.some((r) => r.asset === e.asset.id && r.status === 'error'))
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht gespeichert', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 5000 })
  } finally {
    busy.value = false
  }
}

function reset() {
  step.value = 'upload'
  file.value = null
  report.value = null
  entries.value = []
  errors.value = []
  manual.value = ''
  date.value = new Date().toISOString().slice(0, 10)
}

onMounted(async () => {
  groups.value = (await equipmentApi.groups()).data
})
</script>

<style scoped>
.report { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-2); max-width: 64rem; }
.steps { list-style: none; margin: 0; padding: 0; display: flex; flex-wrap: wrap; gap: var(--jf-space-1) var(--jf-space-2); font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
.steps li { display: inline-flex; align-items: center; gap: var(--jf-space-1); }
.steps span { width: 1.5rem; height: 1.5rem; border-radius: 50%; display: inline-flex; align-items: center; justify-content: center; border: 1px solid var(--jf-color-border); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); }
.steps .is-current { color: var(--jf-color-text); font-weight: var(--jf-weight-semibold); }
.steps .is-current span { background: var(--jf-color-primary); border-color: var(--jf-color-primary); color: var(--jf-color-on-primary); }
.steps .is-done span { background: var(--jf-color-success-surface); border-color: var(--jf-color-success); color: var(--jf-color-success); }
.card { display: grid; gap: var(--jf-space-1-5); padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
.card h2 { margin: 0; font-size: var(--jf-text-lg); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.field { display: grid; gap: 4px; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.group-select { max-width: 20rem; }
.drop { display: grid; justify-items: center; gap: var(--jf-space-0-5); padding: var(--jf-space-4, 2rem) var(--jf-space-2); border: 2px dashed var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-ground); text-align: center; cursor: pointer; }
.drop:focus-within { outline: var(--jf-focus-ring); outline-offset: 2px; }
.drop--over { border-color: var(--jf-color-primary); background: var(--jf-color-selected); }
.drop i { font-size: 2rem; color: var(--jf-color-primary); }
.drop__title { font-weight: var(--jf-weight-semibold); }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
.buttons { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.head__file { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1); }
.head__file i { color: var(--jf-color-primary); }
.head__name { font-weight: var(--jf-weight-semibold); overflow-wrap: anywhere; }
.meta { display: flex; flex-wrap: wrap; align-items: flex-end; gap: var(--jf-space-1-5); }
.check { display: inline-flex; align-items: center; gap: var(--jf-space-1); min-height: 2.5rem; font-size: var(--jf-text-sm); }
.section-head { display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: var(--jf-space-1); }
.unknown { list-style: none; margin: 0; padding: 0; display: grid; gap: 4px; }
.unknown li { display: flex; gap: var(--jf-space-1); align-items: baseline; min-width: 0; }
.unknown__line { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; font-style: italic; }
.mono { font-family: ui-monospace, Consolas, monospace; font-weight: var(--jf-weight-semibold); }
.add { display: flex; flex-wrap: wrap; align-items: flex-end; gap: var(--jf-space-1); }
.add__field { flex: 1 1 18rem; }
.add__field :deep(input) { width: 100%; }
.savebar { position: sticky; bottom: 0; display: flex; justify-content: flex-end; gap: var(--jf-space-1); padding: var(--jf-space-1-5) 0; background: var(--jf-color-ground); border-top: 1px solid var(--jf-color-border); }
.done { justify-items: center; text-align: center; padding: var(--jf-space-4, 2rem); }
.done__icon { font-size: 2.5rem; color: var(--jf-color-success); }
</style>
