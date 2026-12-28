<template>
  <section class="card log" aria-labelledby="log-title">
    <div class="log__head">
      <h3 id="log-title">Fahrzeugbuch</h3>
      <span class="log__tools">
        <Button label="Fahrt" icon="pi pi-map" size="small" severity="secondary" outlined @click="start('trip')" />
        <Button label="Getankt" icon="pi pi-filter-fill" size="small" severity="secondary" outlined @click="start('fuel')" />
        <Button label="Betriebsstunden" icon="pi pi-clock" size="small" severity="secondary" outlined @click="start('hours')" />
        <Button label="Mangel melden" icon="pi pi-exclamation-triangle" size="small" severity="danger" outlined @click="start('defect')" />
      </span>
    </div>

    <div v-if="openDefects.length" class="defects" role="region" aria-label="Offene Mängel">
      <h4>Offene Mängel ({{ openDefects.length }})</h4>
      <ul class="entries">
        <li v-for="e in openDefects" :key="e.id" class="entry entry--defect">
          <button type="button" class="entry__main" @click="edit(e)">
            <span class="entry__date">{{ formatDay(e.date) }}</span>
            <span class="entry__text">
              <strong>{{ e.purpose }} <Tag v-if="e.urgent" severity="danger" value="dringend" /></strong>
              <span class="muted">{{ [e.category, e.state_text, e.responsible && `zuständig: ${e.responsible}`, e.due_date && `bis ${formatDay(e.due_date)}`].filter(Boolean).join(' · ') }}</span>
            </span>
          </button>
          <Button label="Behoben" icon="pi pi-check" size="small" severity="success" text :loading="busyId === e.id" @click="resolve(e)" />
        </li>
      </ul>
    </div>

    <div class="log__bar">
      <SelectButton v-model="filter" :options="filters" option-label="label" option-value="value" :allow-empty="false" aria-label="Einträge filtern" />
      <span v-if="lastKm" class="muted">Letzter km-Stand: <strong>{{ lastKm.toLocaleString('de-DE') }} km</strong></span>
      <span v-if="lastHours" class="muted">Betriebsstunden: <strong>{{ lastHours.toLocaleString('de-DE') }} h</strong></span>
    </div>
    <p v-if="!shown.length" class="muted">Noch keine Einträge.</p>
    <ul v-else class="entries">
      <li v-for="e in shown" :key="e.id" class="entry">
        <button type="button" class="entry__main" :aria-label="`${title(e)} vom ${formatDay(e.date)} bearbeiten`" @click="edit(e)">
          <span class="entry__date">{{ formatDay(e.date) }}<span v-if="e.time_from" class="muted small"> {{ e.time_from.slice(0, 5) }}</span></span>
          <span class="entry__text">
            <strong><i :class="ICONS[e.kind]" aria-hidden="true"></i> {{ title(e) }}<Tag v-if="e.kind === 'defect' && e.resolved" severity="success" value="behoben" class="tag" /></strong>
            <span class="muted">{{ describe(e) }}</span>
          </span>
        </button>
        <Button v-if="canChange" icon="pi pi-trash" text rounded size="small" severity="secondary" :aria-label="`Eintrag vom ${formatDay(e.date)} löschen`" @click="remove(e)" />
      </li>
    </ul>

    <AppDialog v-model:visible="open" :header="(form.id ? 'Bearbeiten: ' : '') + HEADERS[form.kind]" :style="{ width: 'min(32rem, 96vw)' }">
      <form class="form" @submit.prevent="save">
        <div class="form__row">
          <label class="field"><span>Datum</span><InputText v-model="form.date" type="date" required /></label>
          <label v-if="form.kind === 'trip' || form.kind === 'defect'" class="field"><span>{{ form.kind === 'trip' ? 'Abfahrt' : 'Uhrzeit' }}</span><InputText v-model="form.time_from" type="time" /></label>
          <label v-if="form.kind === 'trip'" class="field"><span>Rückkehr</span><InputText v-model="form.time_to" type="time" /></label>
        </div>

        <template v-if="form.kind === 'trip'">
          <label class="field"><span>Anlass</span><InputText v-model="form.purpose" maxlength="120" placeholder="z. B. Einsatz, Übung, Werkstattfahrt" /></label>
          <div class="form__row">
            <label class="field"><span>Start</span><InputText v-model="form.origin" maxlength="50" placeholder="Gerätehaus" /></label>
            <label class="field"><span>Ziel</span><InputText v-model="form.destination" maxlength="50" /></label>
          </div>
          <label class="field"><span>Fahrer/in</span><InputText v-model="form.driver" maxlength="80" /></label>
          <div class="form__row">
            <label class="field"><span>km Beginn</span><InputNumber v-model="form.km_start" :min="0" locale="de-DE" /></label>
            <label class="field"><span>km Ende</span><InputNumber v-model="form.km_end" :min="0" locale="de-DE" /></label>
          </div>
        </template>

        <template v-else-if="form.kind === 'fuel'">
          <div class="form__row">
            <label class="field"><span>Liter</span><InputNumber v-model="form.liters" :min="0" :max-fraction-digits="2" locale="de-DE" required /></label>
            <label class="field"><span>Kosten (€)</span><InputNumber v-model="form.cost" :min="0" :max-fraction-digits="2" locale="de-DE" /></label>
          </div>
          <div class="form__row">
            <label class="field"><span>Kraftstoff</span><InputText v-model="form.fuel_type" maxlength="25" placeholder="Diesel" /></label>
            <label class="field"><span>km-Stand</span><InputNumber v-model="form.km_end" :min="0" locale="de-DE" /></label>
          </div>
          <div class="form__row">
            <label class="field"><span>Tankstelle</span><InputText v-model="form.place" maxlength="60" /></label>
            <label class="field"><span>Beleg-Nr.</span><InputText v-model="form.receipt" maxlength="15" /></label>
          </div>
        </template>

        <template v-else-if="form.kind === 'hours'">
          <label class="field"><span>Gerät / Bezeichnung</span><InputText v-model="form.purpose" maxlength="40" placeholder="z. B. Pumpe, Aggregat" /></label>
          <div class="form__row">
            <label class="field"><span>Zähler Beginn</span><InputNumber v-model="form.hours_start" :min="0" :max-fraction-digits="1" locale="de-DE" /></label>
            <label class="field"><span>Zähler Ende</span><InputNumber v-model="form.hours" :min="0" :max-fraction-digits="1" locale="de-DE" /></label>
          </div>
        </template>

        <template v-else>
          <label class="field"><span>Was ist defekt?</span><InputText v-model="form.purpose" maxlength="50" required placeholder="z. B. Blaulicht hinten links" /></label>
          <div class="form__row">
            <label class="field"><span>Art</span><InputText v-model="form.category" maxlength="30" placeholder="z. B. Elektrik" /></label>
            <label class="field"><span>Gemeldet von</span><InputText v-model="form.driver" maxlength="30" /></label>
          </div>
          <div class="form__row">
            <label class="field"><span>Zuständig</span><InputText v-model="form.responsible" maxlength="30" placeholder="z. B. Gerätewart" /></label>
            <label class="field"><span>Erledigen bis</span><InputText v-model="form.due_date" type="date" /></label>
          </div>
          <label class="field"><span>Bearbeitungsstand</span><InputText v-model="form.state_text" maxlength="30" placeholder="z. B. Teil bestellt" /></label>
          <div class="checks">
            <label class="check"><Checkbox v-model="form.urgent" binary input-id="log-urgent" /> Dringend (nicht einsatzbereit)</label>
            <label class="check"><Checkbox v-model="form.resolved" binary input-id="log-resolved" /> Behoben</label>
            <label v-if="!form.id && canChange" class="check"><Checkbox v-model="toWorkshop" binary input-id="log-workshop" /> In die Werkstatt geben (Auftrag anlegen)</label>
          </div>
        </template>

        <label class="field"><span>{{ form.kind === 'defect' ? 'Erläuterung' : 'Bemerkung' }}</span><Textarea v-model="form.notes" rows="2" auto-resize /></label>
        <p class="muted small">Wird mit MPF abgeglichen (Fahrten-, Tank-, Betriebsstunden- bzw. Mängelbuch des Fahrzeugs).</p>
        <div class="form__buttons">
          <Button label="Abbrechen" text severity="secondary" type="button" @click="open = false" />
          <Button label="Speichern" type="submit" :loading="busy" />
        </div>
      </form>
    </AppDialog>
  </section>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import AppDialog from '@/components/common/AppDialog.vue'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import SelectButton from 'primevue/selectbutton'
import Tag from 'primevue/tag'
import Textarea from 'primevue/textarea'
import { useConfirm } from 'primevue/useconfirm'
import { useToast } from 'primevue/usetoast'
import { equipmentApi } from '@/api/equipment'
import type { VehicleLogEntry, VehicleLogKind } from '@/types/equipment'
import { getApiErrorMessage } from '@/utils/apiError'
import { formatDay } from '@/utils/equipmentDue'

const props = defineProps<{ vehicleId: number; canChange: boolean }>()
const toast = useToast()
const confirm = useConfirm()
const entries = ref<VehicleLogEntry[]>([])
const open = ref(false)
const busy = ref(false)
const busyId = ref<number | null>(null)
const filter = ref<'all' | VehicleLogKind>('all')
const filters = [
  { value: 'all', label: 'Alle' },
  { value: 'trip', label: 'Fahrten' },
  { value: 'fuel', label: 'Tanken' },
  { value: 'hours', label: 'Betriebsstunden' },
  { value: 'defect', label: 'Mängel' },
]
const ICONS: Record<VehicleLogKind, string> = { trip: 'pi pi-map', fuel: 'pi pi-filter-fill', hours: 'pi pi-clock', defect: 'pi pi-exclamation-triangle' }
const HEADERS: Record<VehicleLogKind, string> = { trip: 'Fahrt eintragen', fuel: 'Getankt', hours: 'Betriebsstunden', defect: 'Mangel melden' }

const today = () => new Date().toISOString().slice(0, 10)
const empty = (kind: VehicleLogKind) => ({
  id: null as number | null,
  kind,
  date: today(),
  time_from: '',
  time_to: '',
  purpose: '',
  category: '',
  driver: '',
  origin: '',
  destination: '',
  km_start: null as number | null,
  km_end: null as number | null,
  liters: null as number | null,
  cost: null as number | null,
  fuel_type: '',
  place: '',
  receipt: '',
  hours_start: null as number | null,
  hours: null as number | null,
  responsible: '',
  due_date: '',
  urgent: false,
  state_text: '',
  resolved: false,
  notes: '',
})
const form = reactive(empty('trip'))
const toWorkshop = ref(true)

const num = (v: string | number | null | undefined) => (v === null || v === undefined || v === '' ? null : Number(v))
const lastKm = computed(() => entries.value.map((e) => e.km_end ?? e.km_start ?? 0).reduce((a, b) => Math.max(a, b), 0))
const lastHours = computed(() => entries.value.map((e) => num(e.hours) ?? 0).reduce((a, b) => Math.max(a, b), 0))
const openDefects = computed(() => entries.value.filter((e) => e.kind === 'defect' && !e.resolved))
const shown = computed(() => entries.value.filter((e) => filter.value === 'all' || e.kind === filter.value))

function title(e: VehicleLogEntry) {
  if (e.kind === 'fuel') return 'Getankt'
  if (e.kind === 'trip') return e.purpose || 'Fahrt'
  if (e.kind === 'hours') return e.purpose ? `Betriebsstunden ${e.purpose}` : 'Betriebsstunden'
  return e.purpose || 'Mangel'
}
function describe(e: VehicleLogEntry) {
  const de = (n: number) => n.toLocaleString('de-DE')
  const km = e.km_start != null && e.km_end != null ? `${de(e.km_end - e.km_start)} km` : e.km_end != null ? `${de(e.km_end)} km` : ''
  const route = e.origin || e.destination ? [e.origin, e.destination].filter(Boolean).join(' → ') : ''
  const fuel = e.liters ? `${de(Number(e.liters))} l${e.fuel_type ? ` ${e.fuel_type}` : ''}${e.cost ? ` · ${Number(e.cost).toLocaleString('de-DE', { style: 'currency', currency: 'EUR' })}` : ''}` : ''
  const hours = e.kind === 'hours' && e.hours ? (e.hours_start ? `${de(Number(e.hours_start))} → ${de(Number(e.hours))} h` : `${de(Number(e.hours))} h`) : ''
  const defect = e.kind === 'defect' ? [e.category, e.state_text].filter(Boolean).join(' · ') : ''
  return [route, km, fuel, hours, defect, e.driver, e.notes].filter(Boolean).join(' · ')
}

async function load() {
  entries.value = (await equipmentApi.vehicleLog(props.vehicleId)).data
}
function start(kind: VehicleLogKind) {
  Object.assign(form, empty(kind))
  toWorkshop.value = true
  if (kind === 'trip' && lastKm.value) form.km_start = lastKm.value
  if (kind === 'hours' && lastHours.value) form.hours_start = lastHours.value
  open.value = true
}
function edit(e: VehicleLogEntry) {
  Object.assign(form, empty(e.kind), {
    ...e,
    time_from: e.time_from?.slice(0, 5) ?? '',
    time_to: e.time_to?.slice(0, 5) ?? '',
    due_date: e.due_date ?? '',
    liters: num(e.liters),
    cost: num(e.cost),
    hours_start: num(e.hours_start),
    hours: num(e.hours),
  })
  open.value = true
}
function payload(): Partial<VehicleLogEntry> {
  const dec = (v: number | null) => (v != null ? String(v) : null)
  return {
    vehicle: props.vehicleId,
    kind: form.kind,
    date: form.date,
    time_from: form.time_from || null,
    time_to: form.kind === 'trip' ? form.time_to || null : null,
    purpose: form.purpose.trim(),
    category: form.category.trim(),
    driver: form.driver.trim(),
    origin: form.origin.trim(),
    destination: form.destination.trim(),
    km_start: form.km_start,
    km_end: form.km_end,
    liters: dec(form.liters),
    cost: dec(form.cost),
    fuel_type: form.fuel_type.trim(),
    place: form.place.trim(),
    receipt: form.receipt.trim(),
    hours_start: dec(form.hours_start),
    hours: dec(form.hours),
    responsible: form.responsible.trim(),
    due_date: form.due_date || null,
    urgent: form.urgent,
    state_text: form.state_text.trim(),
    resolved: form.resolved,
    notes: form.notes.trim(),
  }
}
async function save() {
  busy.value = true
  try {
    if (form.id) await equipmentApi.updateVehicleLog(form.id, payload())
    else {
      await equipmentApi.addVehicleLog(payload())
      if (form.kind === 'defect' && toWorkshop.value && props.canChange && !form.resolved) {
        try {
          await equipmentApi.createOrder({ asset: props.vehicleId, source: 'defect', title: form.purpose.trim() })
          toast.add({ severity: 'success', summary: 'Mangel gemeldet', detail: 'Er steht jetzt auch in der zuständigen Werkstatt.', life: 3000 })
        } catch (error) {
          toast.add({ severity: 'warn', summary: 'Mangel gemeldet, aber kein Werkstattauftrag', detail: getApiErrorMessage(error, 'Bitte in der Werkstatt anlegen.'), life: 6000 })
        }
      }
    }
    open.value = false
    await load()
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht gespeichert', detail: getApiErrorMessage(error, 'Bitte Eingaben prüfen.'), life: 8000 })
  } finally {
    busy.value = false
  }
}
async function resolve(e: VehicleLogEntry) {
  busyId.value = e.id
  try {
    await equipmentApi.updateVehicleLog(e.id, { resolved: true })
    toast.add({ severity: 'success', summary: `Behoben: ${e.purpose}`, life: 3000 })
    await load()
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht gespeichert', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 8000 })
  } finally {
    busyId.value = null
  }
}
function remove(e: VehicleLogEntry) {
  confirm.require({
    header: 'Eintrag löschen?',
    message: `${formatDay(e.date)} · ${title(e)} – wird auch in MPF gelöscht.`,
    acceptLabel: 'Löschen',
    rejectLabel: 'Abbrechen',
    acceptClass: 'p-button-danger',
    accept: async () => {
      await equipmentApi.deleteVehicleLog(e.id)
      await load()
    },
  })
}

watch(() => props.vehicleId, () => void load(), { immediate: true })
</script>

<style scoped>
.log { display: grid; gap: var(--jf-space-1); }
.log__head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: var(--jf-space-1); }
.log__head h3 { margin: 0; font-size: var(--jf-text-base); }
.log__tools { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.log__bar { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1-5); }
.defects { display: grid; gap: var(--jf-space-0-5); padding: var(--jf-space-1); border: 1px solid var(--jf-color-danger); border-radius: var(--jf-radius-md); }
.defects h4 { margin: 0; font-size: var(--jf-text-sm); color: var(--jf-color-danger); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.small { font-size: var(--jf-text-xs); }
.entries { list-style: none; margin: 0; padding: 0; }
.entry { display: flex; align-items: center; gap: var(--jf-space-1); min-height: 2.75rem; border-top: 1px solid var(--jf-color-border); font-size: var(--jf-text-sm); }
.entry__main { flex: 1; display: flex; align-items: center; gap: var(--jf-space-1-5); min-width: 0; padding: var(--jf-space-0-5) 0; border: 0; background: none; color: var(--jf-color-text); font: inherit; text-align: left; cursor: pointer; }
.entry__main:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.entry__date { width: 5.5rem; flex: none; color: var(--jf-color-text-muted); }
.entry__text { flex: 1; display: grid; min-width: 0; }
.entry__text i { font-size: 0.8rem; color: var(--jf-color-text-muted); }
.tag { margin-left: 6px; }
.form { display: grid; gap: var(--jf-space-1-5); }
.form__row { display: grid; grid-template-columns: repeat(auto-fit, minmax(9rem, 1fr)); gap: var(--jf-space-1-5); }
.field { display: grid; gap: 4px; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); min-width: 0; }
.field :deep(input), .field :deep(.p-inputnumber), .field :deep(textarea) { width: 100%; }
.checks { display: flex; flex-wrap: wrap; gap: var(--jf-space-2); }
.check { display: inline-flex; align-items: center; gap: 6px; font-size: var(--jf-text-sm); }
.form__buttons { display: flex; justify-content: flex-end; gap: var(--jf-space-1); }
</style>
