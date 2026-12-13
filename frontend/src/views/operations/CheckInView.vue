<template>
  <div class="checkin">
    <h1>Im Einsatz einbuchen</h1>
    <StateView v-if="state" :kind="state" @retry="load" />
    <template v-else>
      <p v-if="!operations.length" class="muted">Gerade läuft kein Einsatz deiner Abteilung.</p>
      <section v-for="op in operations" :key="op.id" class="card" :aria-label="op.keyword">
        <h2>{{ op.keyword || 'Einsatz' }}</h2>
        <p class="muted">{{ formatTime(op.alarm_at) }}<template v-if="op.place"> · {{ op.place }}</template></p>
        <p v-if="op.checked_in && !editing[op.id]" class="ok"><i class="pi pi-check-circle" aria-hidden="true"></i> Du bist eingebucht.</p>
        <form v-if="!op.checked_in || editing[op.id]" class="form" @submit.prevent="checkIn(op.id)">
          <label class="field">
            <span>Fahrzeug</span>
            <Select v-model="form.vehicle" :options="vehicles" option-label="label" option-value="id" placeholder="Fahrzeug wählen" show-clear />
          </label>
          <label class="toggle"><Checkbox v-model="form.respiratory" binary input-id="ci-as" /> Ich bin unter Atemschutz</label>
          <template v-if="form.respiratory">
            <div class="scan">
              <label class="field grow">
                <span>Pressluftatmer (Barcode/QR)</span>
                <InputText v-model="form.apparatusCode" inputmode="numeric" placeholder="scannen oder eintippen" @change="resolve('apparatus')" />
                <small v-if="form.apparatusName" class="muted">{{ form.apparatusName }}</small>
              </label>
              <label class="field grow">
                <span>Maske (Barcode/QR)</span>
                <InputText v-model="form.maskCode" inputmode="numeric" placeholder="scannen oder eintippen" @change="resolve('mask')" />
                <small v-if="form.maskName" class="muted">{{ form.maskName }}</small>
              </label>
            </div>
            <div class="scan">
              <label class="field"><span>Anfangsdruck (bar)</span><InputNumber v-model="form.pressureStart" :min="0" :max="400" input-id="ci-p1" /></label>
              <label class="field"><span>Enddruck (bar)</span><InputNumber v-model="form.pressureEnd" :min="0" :max="400" input-id="ci-p2" /></label>
              <label class="field"><span>Zeit unter Atemschutz (min)</span><InputNumber v-model="form.minutes" :min="0" :max="600" input-id="ci-min" /></label>
            </div>
            <p class="muted">Die Einsatzleitung bestätigt deinen Eintrag; erst dann zählt er als Atemschutz-Nachweis.</p>
          </template>
          <Button type="submit" :label="op.checked_in ? 'Aktualisieren' : 'Einbuchen'" icon="pi pi-sign-in" :loading="busy" class="big" />
        </form>
        <Button v-else label="Angaben ergänzen" text size="small" @click="editing[op.id] = true" />
      </section>
    </template>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Select from 'primevue/select'
import { useToast } from 'primevue/usetoast'
import StateView, { stateForError, type StateKind } from '@/components/common/StateView.vue'
import { equipmentApi } from '@/api/equipment'
import { formatTime, operationsApi, type OpenOperation } from '@/api/operations'
import { classifyApiError, getApiErrorMessage } from '@/utils/apiError'

const toast = useToast()
const operations = ref<OpenOperation[]>([])
const vehicles = ref<{ id: number; label: string }[]>([])
const state = ref<StateKind | null>('loading')
const busy = ref(false)
const editing = reactive<Record<number, boolean>>({})
const form = reactive({
  vehicle: null as number | null, respiratory: false, apparatusCode: '', apparatus: null as number | null, apparatusName: '',
  maskCode: '', mask: null as number | null, maskName: '', pressureStart: null as number | null, pressureEnd: null as number | null, minutes: null as number | null,
})

async function load() {
  try {
    operations.value = (await operationsApi.openForMe()).data
    state.value = null
    if (operations.value.length && !vehicles.value.length) {
      try {
        vehicles.value = (await equipmentApi.assets({ kind: 'vehicle', limit: 200 })).data.results.map((v) => ({ id: v.id, label: [v.name, v.plate].filter(Boolean).join(' · ') }))
      } catch {
        vehicles.value = [] // ohne Geräterechte: ohne Fahrzeugauswahl einbuchen
      }
    }
  } catch (error) {
    state.value = stateForError(classifyApiError(error))
  }
}

async function resolve(which: 'apparatus' | 'mask') {
  const code = (which === 'apparatus' ? form.apparatusCode : form.maskCode).trim()
  if (!code) return
  try {
    const asset = (await equipmentApi.lookup(code)).data
    if (which === 'apparatus') Object.assign(form, { apparatus: asset.id, apparatusName: `${asset.name} ${asset.number}`.trim() })
    else Object.assign(form, { mask: asset.id, maskName: `${asset.name} ${asset.number}`.trim() })
  } catch {
    toast.add({ severity: 'warn', summary: 'Gerät nicht gefunden', detail: code, life: 3000 })
  }
}

async function checkIn(id: number) {
  busy.value = true
  try {
    await operationsApi.checkIn(id, {
      vehicle: form.vehicle, respiratory: form.respiratory, breathing_apparatus: form.apparatus, mask: form.mask,
      pressure_start: form.pressureStart, pressure_end: form.pressureEnd, respiratory_minutes: form.minutes,
    })
    toast.add({ severity: 'success', summary: 'Eingebucht', life: 2500 })
    editing[id] = false
    await load()
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht eingebucht', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 5000 })
  } finally {
    busy.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.checkin { display: grid; gap: var(--jf-space-2); max-width: 36rem; }
.checkin h1 { margin: 0; font-size: var(--jf-text-xl); }
.card { display: grid; gap: var(--jf-space-1-5); padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
.card h2 { margin: 0; font-size: var(--jf-text-lg); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.ok { margin: 0; display: flex; gap: var(--jf-space-1); align-items: center; color: var(--jf-color-success); font-weight: var(--jf-weight-semibold); }
.form { display: grid; gap: var(--jf-space-1-5); }
.field { display: grid; gap: 4px; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); min-width: 0; }
.field :deep(input), .field :deep(.p-select), .field :deep(.p-inputnumber) { width: 100%; }
.toggle { display: flex; align-items: center; gap: var(--jf-space-1); min-height: 2.75rem; font-weight: var(--jf-weight-semibold); }
.scan { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(10rem, 100%), 1fr)); gap: var(--jf-space-1-5); }
.big { min-height: 3rem; }
</style>
