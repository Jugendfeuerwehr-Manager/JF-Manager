<template>
  <div class="vehicles">
    <StateView v-if="state" :kind="state" @retry="load" />
    <template v-else>
      <StateView v-if="!vehicles.length" kind="empty" title="Keine Fahrzeuge" message="Fahrzeuge kommen aus MPF oder werden als Stück der Gruppe Fahrzeuge angelegt." />
      <div v-else class="picker" role="tablist" aria-label="Fahrzeug wählen">
        <button
          v-for="vehicle in vehicles"
          :key="vehicle.id"
          type="button"
          role="tab"
          class="picker__item"
          :class="{ 'is-active': vehicle.id === currentId }"
          :aria-selected="vehicle.id === currentId"
          @click="select(vehicle.id)"
        >
          <span class="picker__name">{{ vehicle.name }}</span>
          <span class="mono">{{ vehicle.plate || vehicle.number }}</span>
          <span v-if="vehicle.overdue" class="picker__dot picker__dot--bad" :aria-label="`${vehicle.overdue} überfällig`"></span>
          <span v-else-if="vehicle.due30" class="picker__dot picker__dot--soon" :aria-label="`${vehicle.due30} bald fällig`"></span>
        </button>
      </div>

      <template v-if="vehicle">
        <section class="card head" aria-labelledby="vehicle-title">
          <div class="head__info">
            <div class="head__title">
              <h2 id="vehicle-title">{{ vehicle.name }}</h2>
              <span v-if="vehicle.plate" class="plate">{{ vehicle.plate }}</span>
              <StatusBadge :label="vehicle.status_display" :severity="statusSeverity[vehicle.status]" />
            </div>
            <span class="muted">{{ [vehicle.model, `${loaded.length} Stücke in ${compartments.length} ${compartments.length === 1 ? 'Geräteraum' : 'Geräteräumen'}`].filter(Boolean).join(' · ') }}</span>
            <div class="head__dues">
              <span v-for="schedule in detail?.schedules ?? []" :key="schedule.id">{{ schedule.title }} <DueBadge :date="schedule.due_date" :bucket="schedule.bucket" /></span>
              <span>Beladung zuletzt kontrolliert: <strong>{{ vehicle.last_load_check ? formatDay(vehicle.last_load_check) : 'noch nie' }}</strong></span>
            </div>
            <dl v-if="keyFacts.length" class="facts">
              <template v-for="fact in keyFacts" :key="fact.label"><dt>{{ fact.label }}</dt><dd>{{ fact.value }}</dd></template>
            </dl>
            <div v-if="detail?.has_fuel_pin" class="pin">
              <span>Tank-PIN:</span>
              <strong v-if="pin" class="pin__value" aria-live="polite">{{ pin }}</strong>
              <Button :label="pin ? 'verbergen' : 'anzeigen'" :icon="pin ? 'pi pi-eye-slash' : 'pi pi-eye'" text size="small" @click="togglePin" />
              <span v-if="detail.details?.fuel_card" class="muted">Karte {{ detail.details.fuel_card }}</span>
            </div>
          </div>
          <div class="head__actions">
            <Button v-if="detail?.may?.change && !checking" label="Bearbeiten" icon="pi pi-pencil" severity="secondary" outlined @click="editOpen = true" />
            <Button v-if="canChange && !checking" label="Stück verladen" icon="pi pi-qrcode" severity="secondary" outlined @click="loadOpen = true" />
            <Button v-if="canChange && !checking" label="Mangel melden" icon="pi pi-exclamation-triangle" severity="secondary" outlined @click="defectText = ''; defectOpen = true" />
            <Button v-if="canInspect && !checking" label="Beladung kontrollieren" icon="pi pi-list-check" @click="startCheck" />
            <template v-if="checking">
              <Button label="Abbrechen" text severity="secondary" @click="checking = false" />
              <Button :label="missing.length ? `Abschließen · ${missing.length} fehlen` : 'Abschließen · alles da'" icon="pi pi-check" :severity="missing.length ? 'danger' : 'success'" :loading="busy" @click="finishCheck" />
            </template>
          </div>
        </section>

        <div v-if="checking" class="checkbar" role="status">
          <strong>Beladung kontrollieren:</strong> Fach für Fach abhaken, was da ist. {{ present.size }} von {{ loaded.length }} abgehakt.
          <button type="button" class="text-link" @click="present = new Set(loaded.map((a) => a.id))">alle abhaken</button>
        </div>

        <StateView v-if="!loaded.length" kind="empty" title="Nichts verladen" message="Diesem Fahrzeug sind noch keine Stücke zugeordnet." />
        <section v-else class="plan" aria-label="Beladeplan">
          <article v-for="room in compartments" :key="room.key" class="card room">
            <header class="room__head">
              <h3><span class="room__code">{{ room.label }}</span></h3>
              <span class="muted">{{ room.items.length }} {{ room.items.length === 1 ? 'Stück' : 'Stücke' }}</span>
            </header>
            <ul class="items">
              <li v-for="item in room.items" :key="item.id" class="item" :class="{ 'item--missing': checking && !present.has(item.id) }">
                <Checkbox v-if="checking" :model-value="present.has(item.id)" binary :input-id="`present-${item.id}`" :aria-label="`${item.name} ${item.number} vorhanden`" @update:model-value="togglePresent(item.id)" />
                <RouterLink :to="{ name: 'equipment-stock', query: { asset: String(item.id) } }" class="item__name">
                  {{ item.name }} <span class="mono">{{ item.number }}</span>
                </RouterLink>
                <span v-if="item.status !== 'ready'" class="item__status">{{ item.status_display }}</span>
                <DueBadge v-if="item.next_due" :date="item.next_due.date" :bucket="item.next_due.bucket" />
              </li>
            </ul>
          </article>
        </section>
        <VehicleLogbook :vehicle-id="vehicle.id" :can-change="canChange" />
      </template>
    </template>

    <Dialog v-model:visible="defectOpen" modal :header="`Mangel an ${vehicle?.name ?? 'Fahrzeug'} melden`" :style="{ width: 'min(28rem, 96vw)' }">
      <form class="form" @submit.prevent="reportDefect">
        <label class="field"><span>Was ist defekt?</span><InputText v-model="defectText" maxlength="120" autofocus placeholder="z. B. Bremsleuchte links" required /></label>
        <p class="muted">Der Mangel landet als Auftrag in der zuständigen Werkstatt (z. B. KFZ).</p>
        <div class="form__buttons">
          <Button label="Abbrechen" text severity="secondary" type="button" @click="defectOpen = false" />
          <Button label="Melden" type="submit" :disabled="!defectText.trim()" :loading="busy" />
        </div>
      </form>
    </Dialog>

    <AssetEditDialog v-if="editOpen && detail" v-model:visible="editOpen" mode="edit" :asset="detail" @saved="onSaved" />
    <Dialog v-model:visible="loadOpen" modal :header="`Auf ${vehicle?.name ?? 'Fahrzeug'} verladen`" :style="{ width: 'min(28rem, 96vw)' }">
      <form class="form" @submit.prevent="loadByCode">
        <label class="field"><span>Barcode oder Nummer</span><InputText v-model="loadCode" autofocus autocomplete="off" placeholder="scannen oder tippen" /></label>
        <label class="field"><span>Geräteraum</span><InputText v-model="loadCompartment" maxlength="10" placeholder="z. B. G3" /></label>
        <p class="muted">Tipp: Geräteraum einmal eintragen und dann mehrere Stücke nacheinander scannen.</p>
        <div class="form__buttons">
          <Button label="Fertig" text severity="secondary" type="button" @click="loadOpen = false" />
          <Button label="Verladen" type="submit" :disabled="!loadCode.trim()" :loading="busy" />
        </div>
      </form>
    </Dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import { useToast } from 'primevue/usetoast'
import StateView, { stateForError, type StateKind } from '@/components/common/StateView.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import AssetEditDialog from '@/components/equipment/AssetEditDialog.vue'
import DueBadge from '@/components/equipment/DueBadge.vue'
import VehicleLogbook from '@/components/equipment/VehicleLogbook.vue'
import { equipmentApi } from '@/api/equipment'
import { useAuthStore } from '@/stores/auth'
import type { Asset, AssetDetail, VehicleRow } from '@/types/equipment'
import { classifyApiError, getApiErrorMessage } from '@/utils/apiError'
import { formatDay, statusSeverity } from '@/utils/equipmentDue'

const route = useRoute()
const router = useRouter()
const toast = useToast()
const auth = useAuthStore()
const canChange = computed(() => auth.hasPerm('equipment.change_asset'))
const canInspect = computed(() => auth.hasPerm('equipment.add_assetinspection'))

const state = ref<StateKind | null>('loading')
const vehicles = ref<VehicleRow[]>([])
const currentId = ref<number | null>(Number(route.query.id) || null)
const detail = ref<AssetDetail | null>(null)
const loaded = ref<Asset[]>([])
const vehicle = computed(() => vehicles.value.find((v) => v.id === currentId.value) ?? null)

const compartments = computed(() => {
  const rooms = new Map<string, Asset[]>()
  for (const asset of loaded.value) {
    const key = asset.compartment || ''
    rooms.set(key, [...(rooms.get(key) ?? []), asset])
  }
  return [...rooms.entries()]
    .sort(([a], [b]) => (a === '' ? 1 : b === '' ? -1 : a.localeCompare(b, 'de', { numeric: true })))
    .map(([key, items]) => ({ key, label: key ? `Geräteraum ${key}` : 'Ohne Geräteraum', items }))
})

async function load() {
  state.value = 'loading'
  try {
    vehicles.value = (await equipmentApi.vehicles()).data
    if (!currentId.value || !vehicles.value.some((v) => v.id === currentId.value)) currentId.value = vehicles.value[0]?.id ?? null
    await loadVehicle()
    state.value = null
  } catch (error) {
    state.value = stateForError(classifyApiError(error))
  }
}
async function loadVehicle() {
  if (!currentId.value) return
  const [d, list] = await Promise.all([
    equipmentApi.asset(currentId.value),
    equipmentApi.assets({ vehicle: currentId.value, limit: 1000 }),
  ])
  detail.value = d.data
  loaded.value = list.data.results
}
async function select(id: number) {
  currentId.value = id
  checking.value = false
  void router.replace({ query: { id: String(id) } })
  await loadVehicle()
}

// --- Mangel melden → Auftrag in der zuständigen Werkstatt ------------------------------------------
const defectOpen = ref(false)
const defectText = ref('')
async function reportDefect() {
  if (!currentId.value) return
  busy.value = true
  try {
    await equipmentApi.createOrder({ asset: currentId.value, source: 'defect', title: defectText.value.trim() })
    defectOpen.value = false
    toast.add({ severity: 'success', summary: 'Mangel gemeldet', detail: 'Er steht jetzt in der Werkstatt.', life: 3000 })
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht gemeldet', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 5000 })
  } finally {
    busy.value = false
  }
}

// --- Fahrzeugdaten, Bearbeiten, Tank-PIN ------------------------------------------------------------
const editOpen = ref(false)
const pin = ref('')
let pinTimer: ReturnType<typeof setTimeout> | undefined
const keyFacts = computed(() => {
  const d = detail.value?.details ?? {}
  const specs = detail.value?.vehicle_fields ?? []
  return ['call_sign', 'crew', 'licence', 'total_weight', 'fuel']
    .filter((key) => d[key] !== undefined && d[key] !== '')
    .map((key) => ({ label: specs.find((s) => s.key === key)?.label ?? key, value: String(d[key]).replace('.', ',') }))
})
async function togglePin() {
  if (pin.value) {
    pin.value = ''
    return
  }
  if (!currentId.value) return
  pin.value = (await equipmentApi.fuelPin(currentId.value)).data.fuel_pin
  clearTimeout(pinTimer)
  pinTimer = setTimeout(() => (pin.value = ''), 60_000) // nicht dauerhaft offen auf dem Bildschirm stehen lassen
}
async function onSaved() {
  pin.value = ''
  vehicles.value = (await equipmentApi.vehicles()).data
  await loadVehicle()
}

// --- Beladung kontrollieren -------------------------------------------------------------------------
const checking = ref(false)
const present = ref(new Set<number>())
const missing = computed(() => loaded.value.filter((a) => !present.value.has(a.id)))
const busy = ref(false)
function startCheck() {
  present.value = new Set()
  checking.value = true
}
function togglePresent(id: number) {
  const next = new Set(present.value)
  if (next.has(id)) next.delete(id)
  else next.add(id)
  present.value = next
}
async function finishCheck() {
  if (!currentId.value) return
  busy.value = true
  try {
    const { data } = await equipmentApi.loadCheck(currentId.value, { missing: missing.value.map((a) => a.id) })
    toast.add({
      severity: data.missing ? 'warn' : 'success',
      summary: data.missing ? `${data.missing} Stück(e) fehlen` : 'Beladung vollständig',
      detail: data.missing ? 'Die Kontrolle bleibt fällig, bis alles wieder da ist.' : undefined,
      life: 4000,
    })
    checking.value = false
    vehicles.value = (await equipmentApi.vehicles()).data
    await loadVehicle()
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht gespeichert', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 5000 })
  } finally {
    busy.value = false
  }
}

// --- Verladen per Scan -------------------------------------------------------------------------------
const loadOpen = ref(false)
const loadCode = ref('')
const loadCompartment = ref('')
async function loadByCode() {
  if (!currentId.value) return
  busy.value = true
  try {
    const found = (await equipmentApi.lookup(loadCode.value.trim())).data
    await equipmentApi.update(found.id, { vehicle: currentId.value, compartment: loadCompartment.value.trim() })
    toast.add({ severity: 'success', summary: `${found.name} ${found.number} verladen`, life: 2000 })
    loadCode.value = ''
    await loadVehicle()
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht verladen', detail: getApiErrorMessage(error, 'Kein Stück mit diesem Code gefunden.'), life: 4000 })
  } finally {
    busy.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.vehicles { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-2); }
.picker { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.picker__item { position: relative; display: grid; justify-items: start; gap: 2px; min-height: 3.25rem; padding: var(--jf-space-0-5) var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; cursor: pointer; }
.picker__item:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.picker__item.is-active { border: 2px solid var(--jf-color-primary); background: var(--jf-color-selected); }
.picker__name { font-weight: var(--jf-weight-bold); }
.picker__dot { position: absolute; top: 6px; right: 6px; width: 8px; height: 8px; border-radius: 50%; }
.picker__dot--bad { background: var(--jf-color-danger); }
.picker__dot--soon { background: var(--jf-color-warning); }
.mono { font-family: ui-monospace, Consolas, monospace; font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.card { padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
.head { display: flex; flex-wrap: wrap; justify-content: space-between; gap: var(--jf-space-2); }
.head__info { display: grid; gap: var(--jf-space-0-5); }
.head__title { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1); }
.head__title h2 { margin: 0; font-size: var(--jf-text-xl); }
.plate { font-family: ui-monospace, Consolas, monospace; font-size: var(--jf-text-sm); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-sm, 4px); padding: 2px 8px; }
.head__dues { display: flex; flex-wrap: wrap; gap: var(--jf-space-1) var(--jf-space-2); font-size: var(--jf-text-sm); }
.head__dues span { display: inline-flex; align-items: center; gap: var(--jf-space-1); }
.facts { display: flex; flex-wrap: wrap; gap: 2px var(--jf-space-2); margin: 0; font-size: var(--jf-text-sm); }
.facts dt { color: var(--jf-color-text-muted); }
.facts dt::after { content: ':'; }
.facts dd { margin: 0 var(--jf-space-1) 0 0; font-weight: var(--jf-weight-semibold); }
.pin { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1); font-size: var(--jf-text-sm); }
.pin__value { font-family: ui-monospace, Consolas, monospace; font-size: var(--jf-text-lg); letter-spacing: 0.15em; }
.head__actions { display: flex; flex-wrap: wrap; align-items: flex-start; gap: var(--jf-space-1); }
.checkbar { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1); padding: var(--jf-space-1) var(--jf-space-1-5); border-radius: var(--jf-radius-md); background: var(--jf-color-info-surface, var(--jf-color-selected)); font-size: var(--jf-text-sm); }
.text-link { border: 0; background: none; padding: 0; color: var(--jf-color-primary); font: inherit; text-decoration: underline; cursor: pointer; }
.plan { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(18rem, 100%), 1fr)); gap: var(--jf-space-1-5); align-items: start; }
.room { display: grid; gap: var(--jf-space-1); }
.room__head { display: flex; align-items: baseline; justify-content: space-between; gap: var(--jf-space-1); }
.room__head h3 { margin: 0; font-size: var(--jf-text-md); }
.room__code { color: var(--jf-color-primary); }
.items { list-style: none; margin: 0; padding: 0; }
.item { display: flex; align-items: center; gap: var(--jf-space-1); min-height: 2.75rem; border-top: 1px solid var(--jf-color-border); font-size: var(--jf-text-sm); }
.item--missing .item__name { color: var(--jf-color-text-muted); }
.item__name { flex: 1; min-width: 0; color: var(--jf-color-text); text-decoration: none; }
.item__name:hover { text-decoration: underline; }
.item__status { font-size: var(--jf-text-xs); font-weight: var(--jf-weight-semibold); color: var(--jf-color-danger); }
.form { display: grid; gap: var(--jf-space-1-5); }
.form :deep(input) { width: 100%; }
.field { display: grid; gap: 4px; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.form__buttons { display: flex; justify-content: flex-end; gap: var(--jf-space-1); }
</style>
