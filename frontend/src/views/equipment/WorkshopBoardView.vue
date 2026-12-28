<template>
  <div class="board">
    <nav class="switch" aria-label="Werkstatt wechseln">
      <RouterLink :to="{ name: 'workshops' }" class="switch__back"><i class="pi pi-arrow-left" aria-hidden="true"></i> Werkstätten</RouterLink>
      <RouterLink v-for="w in others" :key="w.id" :to="{ name: 'workshop-board', params: { id: w.id } }" class="switch__chip" :class="{ 'is-on': w.id === id }" :aria-current="w.id === id ? 'page' : undefined">{{ w.name }}</RouterLink>
    </nav>

    <StateView v-if="state" :kind="state" @retry="load" />
    <template v-else-if="data">
      <header class="head">
        <div>
          <h1>{{ data.workshop.name }}</h1>
          <p class="muted">{{ data.workshop.description || flowText }}</p>
        </div>
        <div class="head__tools">
          <label class="scan">
            <i class="pi pi-qrcode" aria-hidden="true"></i>
            <span class="sr-only">Stück annehmen</span>
            <input ref="scanInput" v-model="code" type="search" placeholder="Stück scannen und annehmen" @keydown.enter.prevent="accept" />
          </label>
          <Button v-if="data.may_manage" icon="pi pi-cog" label="Einrichten" severity="secondary" outlined @click="settingsOpen = true" />
        </div>
      </header>

      <div class="views" role="tablist" aria-label="Ansicht">
        <button type="button" role="tab" class="views__tab" :class="{ 'is-on': view === 'packages' }" :aria-selected="view === 'packages'" @click="setView('packages')">
          <i class="pi pi-box" aria-hidden="true"></i> Pakete
        </button>
        <button type="button" role="tab" class="views__tab" :class="{ 'is-on': view === 'due' }" :aria-selected="view === 'due'" @click="setView('due')">
          <i class="pi pi-calendar" aria-hidden="true"></i> Prüfliste
        </button>
        <button type="button" role="tab" class="views__tab" :class="{ 'is-on': view === 'board' }" :aria-selected="view === 'board'" @click="setView('board')">
          <i class="pi pi-th-large" aria-hidden="true"></i> Arbeitsplatz <span class="views__count">{{ openCount }}</span>
        </button>
        <button type="button" role="tab" class="views__tab" :class="{ 'is-on': view === 'calendar' }" :aria-selected="view === 'calendar'" @click="setView('calendar')">
          <i class="pi pi-calendar-plus" aria-hidden="true"></i> Kalender
        </button>
      </div>

      <WorkPackagesPanel v-if="view === 'packages'" :key="packagesKey" :workshop="id" :stations="data.columns.map((c) => c.station)" @open="openDetail" @changed="load" />
      <DueListView v-else-if="view === 'due'" :workshop="id" @taken="load" />
      <WorkshopCalendar v-else-if="view === 'calendar'" :orders="openOrders" :station-names="stationNames" @reschedule="reschedule" @open="(o) => openDetail(o.asset.id)" />

      <div v-else class="columns" :style="{ '--cols': String(data.columns.length) }">
        <section
          v-for="(col, ci) in data.columns"
          :key="col.station.id"
          class="col"
          :class="{ 'col--over': dropTarget === col.station.id, 'col--done': col.station.is_done }"
          :aria-label="col.station.name"
          @dragover.prevent="dropTarget = col.station.id"
          @dragleave="dropTarget = dropTarget === col.station.id ? null : dropTarget"
          @drop.prevent="onDrop(col.station.id)"
        >
          <div class="col__head">
            <h2>{{ col.station.name }}</h2>
            <span class="col__count">{{ col.orders.length }}</span>
          </div>
          <p v-if="col.station.auto_due_days != null || col.station.asset_status" class="col__rule">
            <template v-if="col.station.auto_due_days != null">plant Prüfungen der nächsten {{ col.station.auto_due_days }} Tage</template>
            <template v-if="col.station.auto_due_days != null && col.station.asset_status"> · </template>
            <template v-if="col.station.asset_status">Status → {{ statusLabel[col.station.asset_status] }}</template>
          </p>
          <article
            v-for="o in col.orders"
            :key="o.id"
            class="card"
            :class="{ 'card--open': detailId === o.asset.id, 'card--closed': o.closed_at }"
            draggable="true"
            @dragstart="dragged = o"
            @dragend="dragged = null; dropTarget = null"
          >
            <button type="button" class="card__main" @click="openDetail(o.asset.id)">
              <span class="card__name">{{ o.asset.name }}</span>
              <span class="mono">{{ [o.asset.group, o.asset.number].filter(Boolean).join('-') }}<template v-if="o.asset.size"> · {{ o.asset.size }}</template></span>
              <span v-if="o.title" class="card__title">{{ o.title }}</span>
              <span class="card__meta">
                <span class="chip" :class="`chip--${o.source}`">{{ o.source_display }}</span>
                <span v-if="o.planned_for" class="chip" :class="{ 'chip--over': o.planned_for < data.today && !o.closed_at }">Termin {{ formatDay(o.planned_for) }}</span>
                <span v-if="o.due_date && o.due_date !== o.planned_for" class="chip" :class="{ 'chip--over': !o.closed_at && (o.due_date < data.today || (o.planned_for ?? '') > o.due_date) }">Frist {{ formatDay(o.due_date) }}</span>
                <span v-if="o.asset.place_label" class="muted small">{{ o.asset.place_label }}</span>
              </span>
            </button>
            <div v-if="!o.closed_at" class="card__move">
              <Button v-if="ci > 0" icon="pi pi-chevron-left" text rounded size="small" severity="secondary" :aria-label="`${o.asset.name} zurück nach ${data.columns[ci - 1]!.station.name}`" @click="move(o, data.columns[ci - 1]!.station.id)" />
              <Button v-if="ci < data.columns.length - 1 && needsProof(o, data.columns[ci + 1]!.station)" :label="o.inspection_code ? 'Prüfung erfassen' : 'Prüfen / Reparatur'" icon="pi pi-check-square" text size="small" :aria-label="`${o.asset.name}: Prüfung oder Reparatur erfassen`" @click="openDetail(o.asset.id)" />
              <Button v-else-if="ci < data.columns.length - 1" :label="data.columns[ci + 1]!.station.name" icon="pi pi-chevron-right" icon-pos="right" text size="small" :aria-label="`${o.asset.name} weiter nach ${data.columns[ci + 1]!.station.name}`" @click="move(o, data.columns[ci + 1]!.station.id)" />
            </div>
          </article>
          <p v-if="!col.orders.length" class="col__empty">{{ col.station.is_done ? 'In den letzten 14 Tagen nichts erledigt.' : 'Leer' }}</p>
        </section>
      </div>
    </template>

    <Drawer v-model:visible="drawerOpen" position="right" class="detail-drawer" header="Stück" @hide="detailId = null">
      <StateView v-if="detailState" :kind="detailState" @retry="detailId && openDetail(detailId)" />
      <AssetDetailPanel v-else-if="detail" :asset="detail">
        <template #actions><AssetActions :asset="detail" @changed="onChanged" /></template>
      </AssetDetailPanel>
    </Drawer>

    <WorkshopSettingsDialog v-if="settingsOpen && data" v-model:visible="settingsOpen" :workshop="data.workshop" @saved="load" />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import Button from 'primevue/button'
import Drawer from 'primevue/drawer'
import { useToast } from 'primevue/usetoast'
import StateView, { stateForError, type StateKind } from '@/components/common/StateView.vue'
import AssetActions from '@/components/equipment/AssetActions.vue'
import AssetDetailPanel from '@/components/equipment/AssetDetailPanel.vue'
import WorkshopCalendar from '@/components/equipment/WorkshopCalendar.vue'
import WorkPackagesPanel from '@/components/equipment/organisms/WorkPackagesPanel.vue'
import WorkshopSettingsDialog from '@/components/equipment/WorkshopSettingsDialog.vue'
import DueListView from '@/views/equipment/DueListView.vue'
import { equipmentApi } from '@/api/equipment'
import type { AssetDetail, WorkOrder, Workshop, WorkshopBoard, WorkshopStation } from '@/types/equipment'
import { classifyApiError, getApiErrorMessage } from '@/utils/apiError'

const route = useRoute()
const toast = useToast()
const id = computed(() => Number(route.params.id))
const data = ref<WorkshopBoard | null>(null)
const others = ref<Workshop[]>([])
const state = ref<StateKind | null>('loading')
const settingsOpen = ref(false)
const code = ref('')
const scanInput = ref<HTMLInputElement | null>(null)
const dragged = ref<WorkOrder | null>(null)
const dropTarget = ref<number | null>(null)
const statusLabel: Record<string, string> = { ready: 'Einsatzbereit', defect: 'Defekt', workshop: 'In der Werkstatt', retired: 'Ausgesondert' }
const flowText = computed(() => data.value?.columns.map((c) => c.station.name).join(' → ') ?? '')
const openCount = computed(() => data.value?.columns.filter((c) => !c.station.is_done).reduce((n, c) => n + c.orders.length, 0) ?? 0)
// Prüfliste (Was ist fällig?) oder Arbeitsplatz (Was liegt gerade wo?) - je Gerät gemerkt
type View = 'packages' | 'due' | 'board' | 'calendar'
const packagesKey = ref(0) // reload the packages after a change in the drawer
const view = ref<View>((() => {
  try {
    const saved = localStorage.getItem('workshop.view')
    return saved === 'board' || saved === 'calendar' || saved === 'due' ? saved : 'packages'
  } catch { return 'packages' }
})())
// Kalender: alle offenen Aufträge (nicht in einer Erledigt-Station) nach Plandatum
const openOrders = computed(() => data.value?.columns.filter((c) => !c.station.is_done).flatMap((c) => c.orders) ?? [])
const stationNames = computed(() => Object.fromEntries((data.value?.columns ?? []).map((c) => [c.station.id, c.station.name])))
function setView(value: View) {
  view.value = value
  try { localStorage.setItem('workshop.view', value) } catch { /* nur Komfort */ }
}
const formatDay = (d: string) => new Date(`${d}T00:00:00`).toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit', year: '2-digit' })

async function load() {
  try {
    const [board, list] = await Promise.all([equipmentApi.board(id.value), others.value.length ? null : equipmentApi.workshops()])
    data.value = board.data
    if (list) others.value = list.data.workshops
    state.value = null
  } catch (error) {
    state.value = stateForError(classifyApiError(error))
  }
}

async function move(order: WorkOrder, station: number) {
  if (order.station === station) return
  try {
    await equipmentApi.updateOrder(order.id, { station })
    await load()
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht verschoben', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 8000 })
  }
}
async function reschedule(order: WorkOrder, plannedFor: string | null) {
  try {
    await equipmentApi.updateOrder(order.id, { planned_for: plannedFor })
    toast.add({ severity: 'success', summary: plannedFor ? `${order.asset.name}: ${formatDay(plannedFor)}` : 'Termin entfernt', life: 2000 })
    await load()
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht umgeplant', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 8000 })
  }
}
/** Prüfaufträge und Mängel enden mit dem Nachweis am Stück, nicht mit einem Klick auf „Fertig“. */
function needsProof(order: WorkOrder, station: WorkshopStation) {
  return station.is_done && (!!order.inspection_code || order.source === 'defect' || order.source === 'recall' || order.asset.status === 'defect')
}
function onDrop(station: number) {
  dropTarget.value = null
  if (dragged.value) void move(dragged.value, station)
}

/** Code genau (Barcode, Nummer, Inventarnummer), sonst Suche mit genau einem Treffer. */
async function findAsset(value: string): Promise<{ id: number; name: string; number: string } | null> {
  try {
    return (await equipmentApi.lookup(value)).data
  } catch {
    const { data } = await equipmentApi.assets({ q: value, limit: 2 })
    return data.results.length === 1 ? data.results[0]! : null
  }
}

async function accept() {
  const value = code.value.trim()
  if (!value) return
  try {
    const asset = await findAsset(value)
    if (!asset) {
      toast.add({ severity: 'warn', summary: 'Stück nicht eindeutig gefunden', detail: `„${value}“ – bitte Barcode oder vollständige Nummer scannen.`, life: 4000 })
      return
    }
    const { data: result } = await equipmentApi.intake([asset.id], id.value, 'Annahme')
    const row = result.results[0]
    if (row?.status === 'done') {
      toast.add({ severity: 'success', summary: `${asset.name} ${asset.number} angenommen`, detail: `liegt jetzt in „${row.station}“`, life: 3000 })
      if (view.value !== 'packages') setView('board')
      packagesKey.value += 1
    } else toast.add({ severity: 'warn', summary: 'Nicht angenommen', detail: row?.error, life: 4000 })
    code.value = ''
    await load()
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht angenommen', detail: getApiErrorMessage(error, value), life: 8000 })
  } finally {
    scanInput.value?.focus()
  }
}

// --- Stück-Detail (Prüfung erfassen, Status …) ---
const detailId = ref<number | null>(null)
const detail = ref<AssetDetail | null>(null)
const detailState = ref<StateKind | null>(null)
const drawerOpen = ref(false)
async function openDetail(assetId: number) {
  detailId.value = assetId
  drawerOpen.value = true
  detailState.value = 'loading'
  try {
    detail.value = (await equipmentApi.asset(assetId)).data
    detailState.value = null
  } catch (error) {
    detailState.value = stateForError(classifyApiError(error))
  }
}
function onChanged(updated: AssetDetail) {
  detail.value = updated
  packagesKey.value += 1
  void load() // z. B. nach erfasster Prüfung schließt der geplante Auftrag
}

watch(id, () => { state.value = 'loading'; void load() })
onMounted(load)
</script>

<style scoped>
.board { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-2); }
.switch { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); align-items: center; }
.switch__back { display: inline-flex; align-items: center; gap: var(--jf-space-1); min-height: 2.5rem; margin-right: var(--jf-space-1); color: var(--jf-color-primary); font-size: var(--jf-text-sm); }
.switch__chip { display: inline-flex; align-items: center; min-height: 2.5rem; padding: 0 var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: 999px; color: var(--jf-color-text); text-decoration: none; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.switch__chip.is-on { background: var(--jf-color-text); color: var(--jf-color-card); border-color: var(--jf-color-text); }
.switch__chip:focus-visible, .switch__back:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-end; gap: var(--jf-space-1-5); }
.head h1 { margin: 0; font-size: var(--jf-text-2xl, 1.75rem); }
.head__tools { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); align-items: center; }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.small { font-size: var(--jf-text-xs); }
.scan { flex: 1 1 20rem; display: flex; align-items: center; gap: var(--jf-space-1); min-height: 2.75rem; min-width: min(20rem, 100%); padding: 0 var(--jf-space-1-5); border: 2px solid var(--jf-color-primary); border-radius: var(--jf-radius-md); background: var(--jf-color-card); color: var(--jf-color-primary); }
.scan input { flex: 1; min-width: 0; border: 0; background: transparent; color: var(--jf-color-text); font: inherit; }
.scan input:focus { outline: 0; }
.scan:focus-within { outline: var(--jf-focus-ring); outline-offset: 2px; }
.views { display: flex; max-width: 100%; overflow-x: auto; gap: 2px; padding: 3px; border-radius: var(--jf-radius-md); background: var(--jf-color-ground); justify-self: start; }
.views__tab { flex: none; display: inline-flex; align-items: center; gap: var(--jf-space-1); min-height: 2.5rem; padding: 0 var(--jf-space-2); border: 0; border-radius: var(--jf-radius-sm, 6px); background: transparent; color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); cursor: pointer; }
.views__tab.is-on { background: var(--jf-color-card); box-shadow: 0 0 0 1px var(--jf-color-border); }
.views__tab:focus-visible { outline: var(--jf-focus-ring); }
.views__count { min-width: 1.5rem; padding: 0 6px; border-radius: 999px; background: var(--jf-color-ground); font-size: var(--jf-text-xs); }
@media (max-width: 480px) { .views { justify-self: stretch; } .views__tab { flex: 1 0 auto; justify-content: center; padding: 0 var(--jf-space-1); } }
.columns { display: grid; grid-template-columns: repeat(var(--cols), minmax(15rem, 1fr)); gap: var(--jf-space-1-5); overflow-x: auto; padding-bottom: var(--jf-space-1); align-items: start; }
.col { display: grid; gap: var(--jf-space-1); align-content: start; min-height: 16rem; padding: var(--jf-space-1-5); border-radius: var(--jf-radius-lg); background: var(--jf-color-ground); border: 2px dashed transparent; }
.col--over { border-color: var(--jf-color-primary); }
.col__head { display: flex; justify-content: space-between; align-items: center; gap: var(--jf-space-1); }
.col__head h2 { margin: 0; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-bold); }
.col__count { min-width: 1.75rem; padding: 0 var(--jf-space-1); border-radius: 999px; background: var(--jf-color-card); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); text-align: center; }
.col__rule { margin: 0; font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
.col__empty { margin: 0; font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
.card { display: grid; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); background: var(--jf-color-card); cursor: grab; }
.card--open { border-color: var(--jf-color-primary); }
.card--closed { opacity: 0.75; cursor: default; }
.card__main { display: grid; gap: 3px; padding: var(--jf-space-1) var(--jf-space-1-5); border: 0; background: none; color: var(--jf-color-text); font: inherit; text-align: left; cursor: pointer; }
.card__main:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.card__name { font-weight: var(--jf-weight-semibold); font-size: var(--jf-text-sm); }
.card__title { font-size: var(--jf-text-sm); }
.card__meta { display: flex; flex-wrap: wrap; gap: var(--jf-space-0-5) var(--jf-space-1); align-items: center; }
.card__move { display: flex; justify-content: space-between; border-top: 1px solid var(--jf-color-border); padding: 2px; }
.mono { font-family: ui-monospace, Consolas, monospace; font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
.chip { font-size: var(--jf-text-xs); padding: 1px 8px; border-radius: 999px; background: var(--jf-color-ground); color: var(--jf-color-text); }
.chip--due { background: var(--jf-color-warning-surface); color: var(--jf-color-warning); }
.chip--defect { background: var(--jf-color-danger-surface); color: var(--jf-color-danger); }
.chip--over { background: var(--jf-color-danger-surface); color: var(--jf-color-danger); font-weight: var(--jf-weight-bold); }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
@media (max-width: 700px) { .columns { grid-template-columns: repeat(var(--cols), minmax(78vw, 1fr)); scroll-snap-type: x mandatory; } .col { scroll-snap-align: start; } }
</style>
