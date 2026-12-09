<template>
  <section class="card log" aria-labelledby="log-title">
    <div class="log__head">
      <h3 id="log-title">Fahrten und Tanken</h3>
      <span class="log__tools">
        <Button label="Fahrt eintragen" icon="pi pi-map" size="small" severity="secondary" outlined @click="start('trip')" />
        <Button label="Getankt" icon="pi pi-filter-fill" size="small" severity="secondary" outlined @click="start('fuel')" />
      </span>
    </div>
    <p v-if="lastKm" class="muted">Letzter Kilometerstand: <strong>{{ lastKm.toLocaleString('de-DE') }} km</strong></p>
    <p v-if="!entries.length" class="muted">Noch keine Einträge.</p>
    <ul v-else class="entries">
      <li v-for="e in entries" :key="e.id" class="entry">
        <span class="entry__date">{{ formatDay(e.date) }}</span>
        <span class="entry__text">
          <strong>{{ e.kind === 'fuel' ? 'Getankt' : e.kind === 'trip' ? e.purpose || 'Fahrt' : 'Betriebsstunden' }}</strong>
          <span class="muted">{{ describe(e) }}</span>
        </span>
        <Button v-if="canChange" icon="pi pi-trash" text rounded size="small" severity="secondary" :aria-label="`Eintrag vom ${formatDay(e.date)} löschen`" @click="remove(e)" />
      </li>
    </ul>

    <Dialog v-model:visible="open" modal :header="form.kind === 'fuel' ? 'Getankt' : 'Fahrt eintragen'" :style="{ width: 'min(28rem, 96vw)' }">
      <form class="form" @submit.prevent="save">
        <label class="field"><span>Datum</span><InputText v-model="form.date" type="date" required /></label>
        <template v-if="form.kind === 'trip'">
          <label class="field"><span>Anlass</span><InputText v-model="form.purpose" maxlength="120" placeholder="z. B. Einsatz, Übung, Werkstattfahrt" /></label>
          <label class="field"><span>Fahrer/in</span><InputText v-model="form.driver" maxlength="80" /></label>
          <div class="form__row">
            <label class="field"><span>km Beginn</span><InputNumber v-model="form.km_start" :min="0" :use-grouping="true" locale="de-DE" /></label>
            <label class="field"><span>km Ende</span><InputNumber v-model="form.km_end" :min="0" :use-grouping="true" locale="de-DE" /></label>
          </div>
        </template>
        <template v-else>
          <div class="form__row">
            <label class="field"><span>Liter</span><InputNumber v-model="form.liters" :min="0" :max-fraction-digits="2" locale="de-DE" required /></label>
            <label class="field"><span>Kosten (€)</span><InputNumber v-model="form.cost" :min="0" :max-fraction-digits="2" locale="de-DE" /></label>
          </div>
          <label class="field"><span>Kilometerstand</span><InputNumber v-model="form.km_end" :min="0" locale="de-DE" /></label>
        </template>
        <label class="field"><span>Bemerkung</span><InputText v-model="form.notes" maxlength="200" /></label>
        <div class="form__buttons">
          <Button label="Abbrechen" text severity="secondary" type="button" @click="open = false" />
          <Button label="Speichern" type="submit" :loading="busy" />
        </div>
      </form>
    </Dialog>
  </section>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import { useConfirm } from 'primevue/useconfirm'
import { useToast } from 'primevue/usetoast'
import { equipmentApi } from '@/api/equipment'
import type { VehicleLogEntry } from '@/types/equipment'
import { getApiErrorMessage } from '@/utils/apiError'
import { formatDay } from '@/utils/equipmentDue'

const props = defineProps<{ vehicleId: number; canChange: boolean }>()
const toast = useToast()
const confirm = useConfirm()
const entries = ref<VehicleLogEntry[]>([])
const open = ref(false)
const busy = ref(false)
const today = () => new Date().toISOString().slice(0, 10)
const form = reactive({ kind: 'trip' as 'trip' | 'fuel', date: today(), purpose: '', driver: '', km_start: null as number | null, km_end: null as number | null, liters: null as number | null, cost: null as number | null, notes: '' })
const lastKm = computed(() => entries.value.map((e) => e.km_end ?? e.km_start ?? 0).reduce((a, b) => Math.max(a, b), 0))

function describe(e: VehicleLogEntry) {
  const km = e.km_start != null && e.km_end != null ? `${(e.km_end - e.km_start).toLocaleString('de-DE')} km` : e.km_end != null ? `${e.km_end.toLocaleString('de-DE')} km` : ''
  const fuel = e.liters ? `${Number(e.liters).toLocaleString('de-DE')} l${e.cost ? ` · ${Number(e.cost).toLocaleString('de-DE', { style: 'currency', currency: 'EUR' })}` : ''}` : ''
  return [km, fuel, e.driver, e.notes].filter(Boolean).join(' · ')
}

async function load() {
  entries.value = (await equipmentApi.vehicleLog(props.vehicleId)).data
}
function start(kind: 'trip' | 'fuel') {
  Object.assign(form, { kind, date: today(), purpose: '', driver: '', km_start: kind === 'trip' && lastKm.value ? lastKm.value : null, km_end: null, liters: null, cost: null, notes: '' })
  open.value = true
}
async function save() {
  busy.value = true
  try {
    await equipmentApi.addVehicleLog({
      vehicle: props.vehicleId,
      kind: form.kind,
      date: form.date,
      purpose: form.purpose.trim(),
      driver: form.driver.trim(),
      km_start: form.km_start,
      km_end: form.km_end,
      liters: form.liters != null ? String(form.liters) : null,
      cost: form.cost != null ? String(form.cost) : null,
      notes: form.notes.trim(),
    })
    open.value = false
    await load()
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht gespeichert', detail: getApiErrorMessage(error, 'Bitte Eingaben prüfen.'), life: 5000 })
  } finally {
    busy.value = false
  }
}
function remove(e: VehicleLogEntry) {
  confirm.require({
    header: 'Eintrag löschen?',
    message: `${formatDay(e.date)} · ${describe(e)}`,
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
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.entries { list-style: none; margin: 0; padding: 0; }
.entry { display: flex; align-items: center; gap: var(--jf-space-1-5); min-height: 2.75rem; border-top: 1px solid var(--jf-color-border); font-size: var(--jf-text-sm); }
.entry__date { width: 5.5rem; flex: none; color: var(--jf-color-text-muted); }
.entry__text { flex: 1; display: grid; min-width: 0; }
.form { display: grid; gap: var(--jf-space-1-5); }
.form__row { display: grid; grid-template-columns: 1fr 1fr; gap: var(--jf-space-1-5); }
.field { display: grid; gap: 4px; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); min-width: 0; }
.field :deep(input), .field :deep(.p-inputnumber) { width: 100%; }
.form__buttons { display: flex; justify-content: flex-end; gap: var(--jf-space-1); }
</style>
