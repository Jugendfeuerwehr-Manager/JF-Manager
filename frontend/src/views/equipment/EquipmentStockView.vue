<template>
  <div class="stock" :class="{ 'stock--detail': wide && detailId }">
    <aside class="filters" aria-label="Filter">
      <label class="search">
        <i class="pi pi-search" aria-hidden="true"></i>
        <input v-model="searchText" type="search" placeholder="Nr., Barcode, Name, Person, Fahrzeug" aria-label="Bestand durchsuchen" />
      </label>
      <div v-if="special" class="special">
        <span>{{ special.label }}</span>
        <button type="button" class="text-link" @click="clearSpecial">entfernen</button>
      </div>
      <fieldset v-for="facet in facetBlocks" :key="facet.key" class="facet">
        <legend>{{ facet.title }}</legend>
        <label v-for="option in facet.options" :key="option.value" class="facet__option">
          <Checkbox v-model="selected[facet.key]" :value="option.value" :input-id="`f-${facet.key}-${option.value}`" />
          <span class="facet__label">{{ option.label }}</span>
          <span class="facet__count">{{ option.count.toLocaleString('de-DE') }}</span>
        </label>
      </fieldset>
      <button v-if="hasFilters" type="button" class="text-link" @click="resetFilters">Alle Filter zurücksetzen</button>
    </aside>

    <section class="list" aria-label="Stücke" :aria-busy="loading">
      <div v-if="picked.length" class="bulkbar" role="toolbar" aria-label="Aktionen für die Auswahl">
        <span class="bulkbar__count">{{ picked.length === 1 ? '1 Stück' : `${picked.length} Stücke` }} ausgewählt</span>
        <Button v-if="canChange" label="Verladen …" icon="pi pi-truck" size="small" severity="contrast" outlined @click="loadOpen = true" />
        <Button v-if="canChange" label="Einlagern …" icon="pi pi-warehouse" size="small" severity="contrast" outlined @click="storeOpen = true" />
        <Button v-if="canChange" label="Status …" size="small" severity="contrast" outlined @click="statusOpen = true" />
        <Button v-if="canInspect" label="Prüfung erfassen" icon="pi pi-check-square" size="small" severity="contrast" outlined @click="openBulkInspect" />
        <Button v-if="canChange" label="Aussondern …" size="small" severity="danger" outlined @click="retireOpen = true" />
        <Button label="Auswahl aufheben" size="small" text severity="secondary" class="bulkbar__clear" @click="picked = []" />
      </div>

      <p class="summary">
        <strong>{{ total.toLocaleString('de-DE') }}</strong> {{ total === 1 ? 'Stück' : 'Stücke' }}<template v-if="!selected.status.includes('retired')"> · ausgesonderte ausgeblendet</template>
      </p>
      <StateView v-if="state" :kind="state" @retry="reload" />
      <StateView v-else-if="!loading && !rows.length" kind="empty" title="Keine Stücke" message="Für diese Filter gibt es keine Stücke." />
      <div v-else class="table-wrap">
        <table class="table">
          <thead>
            <tr>
              <th scope="col" class="col-pick">
                <Checkbox :model-value="allPicked" binary :input-id="'pick-all'" aria-label="Alle sichtbaren auswählen" @update:model-value="toggleAll" />
              </th>
              <th scope="col">Stück</th>
              <th scope="col">Wo / wer</th>
              <th scope="col">Status</th>
              <th scope="col">Nächste Prüfung</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in rows" :key="row.id" :class="{ 'is-open': detailId === row.id }">
              <td class="col-pick"><Checkbox v-model="picked" :value="row.id" :input-id="`pick-${row.id}`" :aria-label="`${row.name} ${row.number} auswählen`" /></td>
              <td>
                <button type="button" class="asset" @click="openDetail(row.id)">
                  <span class="asset__name">{{ row.name }}</span>
                  <span class="mono">{{ [row.group.code, row.number].filter(Boolean).join('-') }}<template v-if="row.model || row.size"> · {{ [row.model, row.size].filter(Boolean).join(' · ') }}</template></span>
                </button>
              </td>
              <td class="place" data-label="Wo">{{ row.place_label || '–' }}</td>
              <td data-label="Status"><StatusBadge :label="row.status_display" :severity="statusSeverity[row.status]" /></td>
              <td data-label="Fällig">
                <DueBadge v-if="row.next_due" :date="row.next_due.date" :bucket="row.next_due.bucket" />
                <span v-else class="muted">–</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-if="rows.length < total" class="more">
        <Button :label="`Weitere ${Math.min(PAGE, total - rows.length)} laden`" text :loading="loading" @click="loadMore" />
      </div>
    </section>

    <aside v-if="wide && detailId" class="detail" aria-label="Stück">
      <div class="detail__bar">
        <span class="muted">Details</span>
        <Button icon="pi pi-times" text rounded severity="secondary" aria-label="Details schließen" @click="closeDetail" />
      </div>
      <StateView v-if="detailState" :kind="detailState" @retry="detailId && openDetail(detailId)" />
      <AssetDetailPanel v-else-if="detail" :asset="detail">
        <template #actions><AssetActions :asset="detail" @changed="onChanged" /></template>
      </AssetDetailPanel>
    </aside>
    <Drawer v-if="!wide" v-model:visible="drawerOpen" position="right" class="detail-drawer" header="Stück" @hide="closeDetail">
      <StateView v-if="detailState" :kind="detailState" @retry="detailId && openDetail(detailId)" />
      <AssetDetailPanel v-else-if="detail" :asset="detail">
        <template #actions><AssetActions :asset="detail" @changed="onChanged" /></template>
      </AssetDetailPanel>
    </Drawer>

    <Dialog v-model:visible="loadOpen" modal header="Verladen" :style="{ width: 'min(28rem, 96vw)' }">
      <form class="form" @submit.prevent="runBulk('load')">
        <label class="field"><span>Fahrzeug</span>
          <Select v-model="loadVehicle" :options="vehicles" option-label="label" option-value="id" placeholder="Fahrzeug wählen" show-clear />
        </label>
        <label v-if="loadVehicle" class="field"><span>Laderaum</span><InputText v-model="loadCompartment" maxlength="10" placeholder="z. B. G3" /></label>
        <p class="muted">{{ loadVehicle ? 'Ausgaben an Personen werden dabei beendet.' : 'Ohne Fahrzeug werden die Stücke abgeladen.' }}</p>
        <div class="form__buttons">
          <Button label="Abbrechen" text severity="secondary" type="button" @click="loadOpen = false" />
          <Button :label="loadVehicle ? `${picked.length} verladen` : `${picked.length} abladen`" type="submit" :loading="busy" />
        </div>
      </form>
    </Dialog>

    <Dialog v-model:visible="storeOpen" modal header="In Geräteraum einlagern" :style="{ width: 'min(28rem, 96vw)' }">
      <form class="form" @submit.prevent="runStore">
        <label class="field"><span>Geräteraum</span>
          <Select v-model="storeRoom" :options="rooms" option-label="name" option-value="id" placeholder="Raum wählen" filter empty-message="Noch keine Räume angelegt" />
        </label>
        <p class="muted">Ausgaben an Personen und Verladungen auf Fahrzeuge werden dabei beendet.</p>
        <RouterLink :to="{ name: 'equipment-rooms' }" class="text-link">Geräteräume verwalten</RouterLink>
        <div class="form__buttons">
          <Button label="Abbrechen" text severity="secondary" type="button" @click="storeOpen = false" />
          <Button :label="`${picked.length} einlagern`" type="submit" :disabled="!storeRoom" :loading="busy" />
        </div>
      </form>
    </Dialog>

    <Dialog v-model:visible="statusOpen" modal header="Status setzen" :style="{ width: 'min(26rem, 96vw)' }">
      <form class="form" @submit.prevent="runBulk('status')">
        <div class="chips" role="radiogroup" aria-label="Status">
          <button v-for="option in statusOptions" :key="option.value" type="button" role="radio" class="chip" :class="{ 'chip--on': bulkStatus === option.value }" :aria-checked="bulkStatus === option.value" @click="bulkStatus = option.value">{{ option.label }}</button>
        </div>
        <div class="form__buttons">
          <Button label="Abbrechen" text severity="secondary" type="button" @click="statusOpen = false" />
          <Button :label="`Für ${picked.length} setzen`" type="submit" :loading="busy" />
        </div>
      </form>
    </Dialog>

    <Dialog v-model:visible="retireOpen" modal :header="`${picked.length} ${picked.length === 1 ? 'Stück' : 'Stücke'} aussondern`" :style="{ width: 'min(28rem, 96vw)' }">
      <form class="form" @submit.prevent="runBulk('retire')">
        <div class="chips" role="radiogroup" aria-label="Grund">
          <button v-for="option in reasonOptions" :key="option" type="button" role="radio" class="chip" :class="{ 'chip--on': retireReason === option }" :aria-checked="retireReason === option" @click="retireReason = retireReason === option ? '' : option">{{ option }}</button>
        </div>
        <InputText v-model="retireReason" maxlength="30" placeholder="oder eigenen Grund eingeben" aria-label="Grund" />
        <label class="field"><span>Ausgesondert am</span><InputText v-model="retireDate" type="date" required /></label>
        <p class="muted">Zuteilungen und Prüffristen entfallen; der Verlauf bleibt erhalten.</p>
        <div class="form__buttons">
          <Button label="Abbrechen" text severity="secondary" type="button" @click="retireOpen = false" />
          <Button label="Aussondern" severity="danger" type="submit" :loading="busy" />
        </div>
      </form>
    </Dialog>

    <BulkInspectDialog v-if="inspectOpen" v-model:visible="inspectOpen" :assets="pickedRows" @done="afterBulk" />
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import Dialog from 'primevue/dialog'
import Drawer from 'primevue/drawer'
import InputText from 'primevue/inputtext'
import Select from 'primevue/select'
import { useToast } from 'primevue/usetoast'
import StateView, { stateForError, type StateKind } from '@/components/common/StateView.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import AssetActions from '@/components/equipment/AssetActions.vue'
import AssetDetailPanel from '@/components/equipment/AssetDetailPanel.vue'
import BulkInspectDialog from '@/components/equipment/BulkInspectDialog.vue'
import DueBadge from '@/components/equipment/DueBadge.vue'
import { equipmentApi } from '@/api/equipment'
import { useAuthStore } from '@/stores/auth'
import type { Asset, AssetDetail, AssetStatus, StockFacets, StorageRoom } from '@/types/equipment'
import { classifyApiError, getApiErrorMessage } from '@/utils/apiError'
import { statusSeverity } from '@/utils/equipmentDue'

const PAGE = 100
const route = useRoute()
const router = useRouter()
const toast = useToast()
const auth = useAuthStore()
const canChange = computed(() => auth.hasPerm('equipment.change_asset'))
const canInspect = computed(() => auth.hasPerm('equipment.add_assetinspection'))

const csv = (value: unknown) => (typeof value === 'string' && value ? value.split(',') : [])
const selected = reactive<{ group: string[]; status: string[]; place: string[]; room: string[] }>({
  group: csv(route.query.group),
  status: csv(route.query.status),
  place: csv(route.query.place),
  room: csv(route.query.room),
})
const searchText = ref(typeof route.query.q === 'string' ? route.query.q : '')
const search = ref(searchText.value)
const retireDue = ref(route.query.retire_due === '1')
const stale = ref(route.query.stale === '1')
const special = computed(() =>
  retireDue.value ? { label: 'Aussonderung fällig' } : stale.value ? { label: 'Seit über 30 Tagen defekt/Werkstatt' } : null
)

const rows = ref<Asset[]>([])
const total = ref(0)
const facets = ref<StockFacets | null>(null)
const loading = ref(false)
const state = ref<StateKind | null>('loading')
const picked = ref<number[]>([])

const filterParams = computed(() => ({
  group: selected.group.join(',') || undefined,
  status: selected.status.join(',') || undefined,
  place: selected.place.join(',') || undefined,
  room: selected.room.join(',') || undefined,
  q: search.value.trim() || undefined,
  retire_due: retireDue.value ? '1' : undefined,
  stale: stale.value ? '1' : undefined,
}))
const hasFilters = computed(() => Object.values(filterParams.value).some(Boolean))

const facetBlocks = computed(() => {
  const f = facets.value
  if (!f) return []
  return [
    { key: 'group' as const, title: 'Gerätegruppe', options: f.group },
    { key: 'status' as const, title: 'Status', options: f.status },
    { key: 'place' as const, title: 'Wo', options: f.place },
    ...(f.room?.length ? [{ key: 'room' as const, title: 'Geräteraum', options: f.room }] : []),
  ]
})

async function reload() {
  loading.value = true
  try {
    const [list, facetResponse] = await Promise.all([
      equipmentApi.assets({ ...filterParams.value, limit: PAGE, offset: 0 }),
      equipmentApi.facets(filterParams.value),
    ])
    rows.value = list.data.results
    total.value = list.data.count
    facets.value = facetResponse.data
    state.value = null
  } catch (error) {
    state.value = stateForError(classifyApiError(error))
  } finally {
    loading.value = false
  }
}
async function loadMore() {
  loading.value = true
  try {
    const list = await equipmentApi.assets({ ...filterParams.value, limit: PAGE, offset: rows.value.length })
    rows.value = [...rows.value, ...list.data.results]
  } finally {
    loading.value = false
  }
}

let timer: ReturnType<typeof setTimeout> | undefined
watch(searchText, (value) => {
  clearTimeout(timer)
  timer = setTimeout(() => (search.value = value), 300)
})
watch(filterParams, (value) => {
  picked.value = []
  const query: Record<string, string> = {}
  for (const [key, v] of Object.entries(value)) if (v) query[key] = String(v)
  if (detailId.value) query.asset = String(detailId.value)
  void router.replace({ query })
  void reload()
})

function resetFilters() {
  selected.group = []
  selected.status = []
  selected.place = []
  selected.room = []
  searchText.value = ''
  search.value = ''
  clearSpecial()
}
function clearSpecial() {
  retireDue.value = false
  stale.value = false
}

const allPicked = computed(() => rows.value.length > 0 && rows.value.every((r) => picked.value.includes(r.id)))
function toggleAll(value: boolean) {
  picked.value = value ? rows.value.map((r) => r.id) : []
}
const pickedRows = computed(() => rows.value.filter((r) => picked.value.includes(r.id)))

// --- Detail ---------------------------------------------------------------------------------------
const media = window.matchMedia('(min-width: 1200px)')
const wide = ref(media.matches)
const onMedia = () => (wide.value = media.matches)
media.addEventListener('change', onMedia)
onBeforeUnmount(() => media.removeEventListener('change', onMedia))
const detailId = ref<number | null>(null)
const detail = ref<AssetDetail | null>(null)
const detailState = ref<StateKind | null>(null)
const drawerOpen = ref(false)

async function openDetail(id: number) {
  detailId.value = id
  drawerOpen.value = !wide.value
  detailState.value = 'loading'
  void router.replace({ query: { ...route.query, asset: String(id) } })
  try {
    detail.value = (await equipmentApi.asset(id)).data
    detailState.value = null
  } catch (error) {
    detailState.value = stateForError(classifyApiError(error))
  }
}
function closeDetail() {
  detailId.value = null
  detail.value = null
  drawerOpen.value = false
  const { asset: _asset, ...rest } = route.query
  void router.replace({ query: rest })
}
function onChanged(updated: AssetDetail) {
  detail.value = updated
  detailId.value = updated.id
  const index = rows.value.findIndex((r) => r.id === updated.id)
  if (index >= 0) rows.value[index] = { ...rows.value[index], ...updated }
  else void reload()
}

// --- Mehrfachaktionen -------------------------------------------------------------------------------
const busy = ref(false)
const loadOpen = ref(false)
const statusOpen = ref(false)
const retireOpen = ref(false)
const inspectOpen = ref(false)
const vehicles = ref<{ id: number; label: string }[]>([])
const loadVehicle = ref<number | null>(null)
const loadCompartment = ref('')
const bulkStatus = ref<AssetStatus>('ready')
const statusOptions: { value: AssetStatus; label: string }[] = [
  { value: 'ready', label: 'Einsatzbereit' },
  { value: 'defect', label: 'Defekt' },
  { value: 'workshop', label: 'In der Werkstatt' },
]
const reasonOptions = ['Alter', 'Defekt', 'Verschleiß', 'Verlust']
const retireReason = ref('')
const retireDate = ref(new Date().toISOString().slice(0, 10))

watch(loadOpen, async (open) => {
  if (!open || vehicles.value.length) return
  vehicles.value = (await equipmentApi.vehicles()).data.map((v) => ({ id: v.id, label: [v.name, v.plate].filter(Boolean).join(' · ') }))
})

function openBulkInspect() {
  inspectOpen.value = true
}

async function runBulk(action: 'load' | 'status' | 'retire') {
  busy.value = true
  try {
    const payload =
      action === 'load'
        ? { assets: picked.value, action, vehicle: loadVehicle.value, compartment: loadCompartment.value }
        : action === 'status'
          ? { assets: picked.value, action, status: bulkStatus.value }
          : { assets: picked.value, action, reason: retireReason.value.trim(), date: retireDate.value }
    const { data } = await equipmentApi.bulk(payload)
    const failed = data.results.filter((r) => r.status === 'error')
    toast.add({
      severity: failed.length ? 'warn' : 'success',
      summary: `${data.done} ${data.done === 1 ? 'Stück' : 'Stücke'} geändert`,
      detail: failed.length ? `${failed.length} nicht geändert: ${failed[0]?.error ?? ''}` : undefined,
      life: 4000,
    })
    loadOpen.value = statusOpen.value = retireOpen.value = false
    afterBulk()
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht gespeichert', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 5000 })
  } finally {
    busy.value = false
  }
}
const storeOpen = ref(false)
const storeRoom = ref<number | null>(null)
const rooms = ref<StorageRoom[]>([])
watch(storeOpen, async (open) => {
  if (open) rooms.value = (await equipmentApi.rooms()).data.rooms
})
async function runStore() {
  if (!storeRoom.value) return
  busy.value = true
  try {
    const { data } = await equipmentApi.storeInRoom(storeRoom.value, picked.value)
    const failed = data.results.filter((r) => r.status === 'error')
    toast.add({
      severity: failed.length ? 'warn' : 'success',
      summary: `${data.done} ${data.done === 1 ? 'Stück' : 'Stücke'} eingelagert`,
      detail: failed.length ? `${failed.length} nicht eingelagert: ${failed[0]?.error ?? ''}` : undefined,
      life: 4000,
    })
    storeOpen.value = false
    afterBulk()
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht gespeichert', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 5000 })
  } finally {
    busy.value = false
  }
}
function afterBulk() {
  picked.value = []
  void reload()
  if (detailId.value) void openDetail(detailId.value)
}

onMounted(() => {
  void reload()
  const asset = Number(route.query.asset)
  if (asset) void openDetail(asset)
})
</script>

<style scoped>
.stock { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-2); align-items: start; }
@media (min-width: 900px) { .stock { grid-template-columns: 15rem minmax(0, 1fr); } }
@media (min-width: 1200px) { .stock--detail { grid-template-columns: 15rem minmax(0, 1fr) minmax(22rem, 26rem); } }
.filters { display: grid; gap: var(--jf-space-2); }
.search { display: flex; align-items: center; gap: var(--jf-space-1); min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1-5); border: 1px solid var(--p-form-field-border-color); border-radius: var(--jf-radius-md); background: var(--p-form-field-background); color: var(--jf-color-text-muted); }
.search input { flex: 1; min-width: 0; border: 0; background: transparent; color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); }
.search input:focus { outline: 0; }
.search:focus-within { outline: var(--jf-focus-ring); outline-offset: 2px; }
.special { display: flex; align-items: center; justify-content: space-between; gap: var(--jf-space-1); padding: var(--jf-space-1) var(--jf-space-1-5); border-radius: var(--jf-radius-md); background: var(--jf-color-selected); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.facet { margin: 0; padding: 0; border: 0; display: grid; gap: 2px; }
.facet legend { padding: 0 0 var(--jf-space-0-5); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); letter-spacing: 0.06em; text-transform: uppercase; color: var(--jf-color-text-muted); }
.facet__option { display: flex; align-items: center; gap: var(--jf-space-1); min-height: 2.25rem; font-size: var(--jf-text-sm); cursor: pointer; }
.facet__label { flex: 1; }
.facet__count { font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
.text-link { justify-self: start; border: 0; background: none; padding: 0; color: var(--jf-color-primary); font: inherit; font-size: var(--jf-text-sm); text-decoration: underline; cursor: pointer; }
.list { display: grid; gap: var(--jf-space-1); min-width: 0; }
.summary { margin: 0; font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
.bulkbar { position: sticky; top: var(--jf-space-1); z-index: 2; display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1); padding: var(--jf-space-1) var(--jf-space-1-5); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); border: 1px solid var(--jf-color-primary); }
.bulkbar__count { font-weight: var(--jf-weight-semibold); margin-right: var(--jf-space-1); }
.bulkbar__clear { margin-left: auto; }
.table-wrap { overflow-x: auto; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
.table { width: 100%; border-collapse: collapse; font-size: var(--jf-text-sm); }
.table th { text-align: left; padding: var(--jf-space-1) var(--jf-space-1); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); letter-spacing: 0.04em; text-transform: uppercase; color: var(--jf-color-text-muted); border-bottom: 1px solid var(--jf-color-border); }
.table td { padding: var(--jf-space-0-5) var(--jf-space-1); border-bottom: 1px solid var(--jf-color-border); vertical-align: middle; }
.table tr:last-child td { border-bottom: 0; }
.table tr.is-open td { background: var(--jf-color-selected); }
.col-pick { width: 2.5rem; }
.asset { display: grid; gap: 2px; padding: var(--jf-space-0-5) 0; border: 0; background: none; color: var(--jf-color-text); font: inherit; text-align: left; cursor: pointer; min-height: 2.75rem; }
.asset:focus-visible { outline: var(--jf-focus-ring); }
.asset__name { font-weight: var(--jf-weight-semibold); }
.mono { font-family: ui-monospace, Consolas, monospace; font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
.place { color: var(--jf-color-text-muted); }
.muted { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); margin: 0; }
.more { display: flex; justify-content: center; }
.detail { position: sticky; top: var(--jf-space-1); max-height: calc(100vh - 2rem); overflow: auto; padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
.detail__bar { display: flex; align-items: center; justify-content: space-between; margin-bottom: var(--jf-space-1); }
.form { display: grid; gap: var(--jf-space-1-5); }
.form :deep(input), .form :deep(.p-select) { width: 100%; }
.field { display: grid; gap: 4px; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.form__buttons { display: flex; justify-content: flex-end; gap: var(--jf-space-1); }
.chips { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.chip { min-height: 2.5rem; padding: 0 var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: 999px; background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); cursor: pointer; }
.chip:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.chip--on { border-color: var(--jf-color-primary); background: var(--jf-color-selected); color: var(--jf-color-primary); font-weight: var(--jf-weight-semibold); }
@media (max-width: 640px) {
  .table thead { display: none; }
  .table tr { display: grid; grid-template-columns: 2.5rem 1fr auto; gap: 2px var(--jf-space-1); padding: var(--jf-space-1); border-bottom: 1px solid var(--jf-color-border); }
  .table td { border: 0; padding: 0; }
  .table td.col-pick { grid-row: span 3; }
  .table td[data-label="Status"] { grid-column: 3; grid-row: 1; }
  .table td.place, .table td[data-label="Fällig"] { grid-column: 2 / span 2; }
}
</style>
