<template>
  <section class="block" aria-labelledby="psa-heading">
    <header class="block__header">
      <div>
        <h2 id="psa-heading">Persönliche Schutzausrüstung</h2>
        <p class="muted">Einzelstücke mit Nummer und Prüffrist – z. B. Einsatzjacke, Helm, Atemschutzmaske.</p>
      </div>
      <Button v-if="canChange" label="Stück ausgeben" icon="pi pi-arrow-right" size="small" @click="pickOpen = true" />
    </header>

    <div v-if="picked.length" class="bulkbar" role="toolbar" aria-label="Aktionen für die Auswahl">
      <span class="bulkbar__count">{{ picked.length === 1 ? '1 Stück' : `${picked.length} Stücke` }} ausgewählt</span>
      <Button v-if="canChange && picked.length > 1" label="Set bilden …" icon="pi pi-link" size="small" severity="contrast" outlined @click="setName = ''; setBarcode = ''; setOpen = true" />
      <Button v-if="canChange" label="Zurücknehmen" icon="pi pi-arrow-left" size="small" severity="contrast" outlined :loading="busy" @click="releasePicked" />
      <Button v-if="canChange" label="In die Werkstatt" icon="pi pi-wrench" size="small" severity="contrast" outlined :loading="busy" @click="toWorkshop" />
      <Button v-if="canInspect" label="Prüfung erfassen" icon="pi pi-check-square" size="small" severity="contrast" outlined @click="inspectOpen = true" />
      <RouterLink :to="{ name: 'equipment-labels', query: { ids: picked.join(',') } }" class="p-button p-button-outlined p-button-contrast p-button-sm label-link"><i class="pi pi-qrcode" aria-hidden="true"></i> Etiketten</RouterLink>
      <Button label="Auswahl aufheben" size="small" text severity="secondary" class="bulkbar__clear" @click="picked = []" />
    </div>

    <StateView v-if="state" :kind="state" class="compact" @retry="load" />
    <ul v-else-if="assets.length" class="rows">
      <li v-for="asset in assets" :key="asset.id" class="rows__item">
        <Checkbox v-if="canChange || canInspect" v-model="picked" :value="asset.id" :input-id="`psa-pick-${asset.id}`" :aria-label="`${asset.name} ${asset.number} auswählen`" />
        <button type="button" class="rows__main" @click="open(asset.id)">
          <span class="rows__title">{{ asset.name }}<span v-if="asset.size" class="muted"> · Gr. {{ asset.size }}</span></span>
          <span class="rows__meta"><span class="mono">{{ [asset.group.code, asset.number].filter(Boolean).join('-') }}</span> · {{ asset.group.name }}<template v-if="asset.assigned_since"> · seit {{ formatDay(asset.assigned_since) }}</template></span>
        </button>
        <button v-if="asset.bundle" type="button" class="set-chip" :aria-label="`Set ${asset.bundle.name} öffnen`" @click="setId = asset.bundle.id"><i class="pi pi-link" aria-hidden="true"></i> {{ asset.bundle.name }}</button>
        <DueBadge v-if="asset.next_due" :date="asset.next_due.date" :bucket="asset.next_due.bucket" />
        <StatusBadge v-else label="keine Prüffrist" />
      </li>
    </ul>
    <p v-else class="muted">Diesem Mitglied ist kein Einzelstück zugeteilt.</p>

    <Drawer v-model:visible="drawerOpen" position="right" header="Stück" class="asset-drawer">
      <AssetDetailPanel v-if="detail" :asset="detail">
        <template #actions><AssetActions :asset="detail" @changed="onChanged" /></template>
      </AssetDetailPanel>
    </Drawer>

    <AppDialog v-model:visible="pickOpen" header="Stück ausgeben" :style="{ width: 'min(34rem, 96vw)' }" @show="searchFree">
      <div class="pick">
        <label class="search">
          <i class="pi pi-search" aria-hidden="true"></i>
          <input v-model="freeQuery" type="search" placeholder="Nummer, Barcode, Bezeichnung oder Größe" aria-label="Freie Stücke durchsuchen" @input="searchFreeSoon" />
        </label>
        <p class="muted">Freie, einsatzbereite Schutzkleidung. Die Ausgabe wird auch in MPF eingetragen.</p>
        <ul class="free">
          <li v-for="asset in free" :key="asset.id">
            <button type="button" class="free__item" :disabled="busy" @click="assign(asset)">
              <span class="rows__title">{{ asset.name }}<span v-if="asset.size" class="muted"> · Gr. {{ asset.size }}</span></span>
              <span class="rows__meta"><span class="mono">{{ asset.number }}</span><template v-if="asset.barcode"> · {{ asset.barcode }}</template></span>
            </button>
          </li>
        </ul>
        <p v-if="!free.length" class="muted">Kein freies Stück gefunden.</p>
      </div>
    </AppDialog>

    <AppDialog kind="short" v-model:visible="setOpen" header="Set bilden" :style="{ width: 'min(28rem, 96vw)' }">
      <form class="pick" @submit.prevent="createSet">
        <p class="muted">Die {{ picked.length }} Stücke werden ab jetzt zusammen ausgegeben, zurückgenommen und geprüft (z. B. Loop-System).</p>
        <label class="field"><span>Name</span><InputText v-model="setName" maxlength="100" autofocus /></label>
        <label class="field"><span>Barcode des Sets</span><InputText v-model="setBarcode" maxlength="60" placeholder="optional" /></label>
        <Button label="Set bilden" type="submit" :disabled="!setName.trim()" :loading="busy" />
      </form>
    </AppDialog>

    <BulkInspectDialog v-if="inspectOpen" v-model:visible="inspectOpen" :assets="pickedAssets" @done="afterBulk" />
    <AssetSetDialog v-if="setId" :visible="!!setId" :set-id="setId" @update:visible="setId = null" @changed="load" />
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import AppDialog from '@/components/common/AppDialog.vue'
import Drawer from 'primevue/drawer'
import InputText from 'primevue/inputtext'
import { useToast } from 'primevue/usetoast'
import AssetSetDialog from '@/components/equipment/AssetSetDialog.vue'
import BulkInspectDialog from '@/components/equipment/BulkInspectDialog.vue'
import StateView, { stateForError, type StateKind } from '@/components/common/StateView.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import AssetActions from '@/components/equipment/AssetActions.vue'
import AssetDetailPanel from '@/components/equipment/AssetDetailPanel.vue'
import DueBadge from '@/components/equipment/DueBadge.vue'
import { equipmentApi } from '@/api/equipment'
import { useAuthStore } from '@/stores/auth'
import { classifyApiError, getApiErrorMessage } from '@/utils/apiError'
import type { Asset, AssetDetail } from '@/types/equipment'
import { formatDay } from '@/utils/equipmentDue'

const props = defineProps<{ memberId: number }>()
const emit = defineEmits<{ loaded: [assets: Asset[]] }>()
const auth = useAuthStore()
const toast = useToast()

const assets = ref<Asset[]>([])
const state = ref<StateKind | null>('loading')
const detail = ref<AssetDetail | null>(null)
const drawerOpen = ref(false)
const pickOpen = ref(false)
const free = ref<Asset[]>([])
const freeQuery = ref('')
const busy = ref(false)
const canChange = computed(() => auth.hasPerm('equipment.change_asset'))

async function load() {
  state.value = 'loading'
  try {
    const response = await equipmentApi.assets({ member: props.memberId, limit: 200 })
    assets.value = response.data.results
    state.value = null
    emit('loaded', assets.value)
  } catch (error) {
    state.value = stateForError(classifyApiError(error))
  }
}

async function open(id: number) {
  detail.value = (await equipmentApi.asset(id)).data
  drawerOpen.value = true
}

function onChanged(updated: AssetDetail) {
  detail.value = updated
  if (updated.member?.id !== props.memberId) drawerOpen.value = false
  void load()
}

let timer: ReturnType<typeof setTimeout> | undefined
function searchFreeSoon() {
  clearTimeout(timer)
  timer = setTimeout(searchFree, 250)
}
async function searchFree() {
  const response = await equipmentApi.assets({ assignable: '1', kind: 'psa', q: freeQuery.value.trim() || undefined, limit: 30 })
  free.value = response.data.results
}

async function assign(asset: Asset) {
  busy.value = true
  try {
    await equipmentApi.assign(asset.id, props.memberId)
    toast.add({ severity: 'success', summary: `${asset.name} ${asset.number} ausgegeben`, life: 2500 })
    pickOpen.value = false
    await load()
  } catch {
    toast.add({ severity: 'error', summary: 'Ausgabe fehlgeschlagen', life: 8000 })
  } finally {
    busy.value = false
  }
}

// --- Auswahl und Sammelaktionen (wie im Bestand) --------------------------------------------------
const canInspect = computed(() => auth.hasPerm('equipment.add_assetinspection'))
const picked = ref<number[]>([])
const pickedAssets = computed(() => assets.value.filter((a) => picked.value.includes(a.id)))
const inspectOpen = ref(false)
const setOpen = ref(false)
const setName = ref('')
const setBarcode = ref('')
const setId = ref<number | null>(null)

function report(done: number, failed: string[], verb: string) {
  toast.add({
    severity: failed.length ? 'warn' : 'success',
    summary: `${done} ${done === 1 ? 'Stück' : 'Stücke'} ${verb}`,
    detail: failed.length ? `${failed.length} nicht: ${failed[0]}` : undefined,
    life: 4000,
  })
}

function afterBulk() {
  picked.value = []
  void load()
}

async function createSet() {
  busy.value = true
  try {
    await equipmentApi.createSet({ name: setName.value.trim(), barcode: setBarcode.value.trim(), assets: picked.value })
    toast.add({ severity: 'success', summary: `Set „${setName.value.trim()}“ gebildet`, life: 3000 })
    setOpen.value = false
    afterBulk()
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht gebildet', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 8000 })
  } finally {
    busy.value = false
  }
}

async function releasePicked() {
  busy.value = true
  const failed: string[] = []
  let done = 0
  // Genau die markierten Stücke (auch einzelne Teile eines Sets), nicht das ganze Set
  for (const id of picked.value) {
    try {
      await equipmentApi.release(id, true)
      done++
    } catch (error) {
      failed.push(getApiErrorMessage(error, 'Fehler'))
    }
  }
  busy.value = false
  report(done, failed, 'zurückgenommen')
  afterBulk()
}

async function toWorkshop() {
  busy.value = true
  try {
    const { data } = await equipmentApi.intake(picked.value, undefined, 'Vom Mitglied abgegeben')
    report(data.done, data.results.filter((r) => r.status === 'error').map((r) => r.error ?? ''), 'in die Werkstatt gegeben')
    afterBulk()
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht angenommen', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 8000 })
  } finally {
    busy.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.block { display: grid; gap: var(--jf-space-1-5); }
.block__header { display: flex; align-items: flex-start; justify-content: space-between; gap: var(--jf-space-1-5); flex-wrap: wrap; }
.block__header h2 { margin: 0; font-size: var(--jf-text-md); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); font-weight: normal; }
.mono { font-family: ui-monospace, Consolas, monospace; }
.rows { list-style: none; margin: 0; padding: 0; }
.rows__item { display: flex; align-items: center; justify-content: space-between; gap: var(--jf-space-1); min-height: 3.25rem; border-bottom: 1px solid var(--jf-color-border); }
.rows__item:last-child { border-bottom: 0; }
.rows__main { display: grid; gap: 2px; min-width: 0; padding: var(--jf-space-1) 0; border: 0; background: none; color: var(--jf-color-text); font: inherit; text-align: left; cursor: pointer; }
.rows__main:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; border-radius: var(--jf-radius-sm); }
.rows__title { font-weight: var(--jf-weight-semibold); font-size: var(--jf-text-sm); }
.rows__meta { color: var(--jf-color-text-muted); font-size: var(--jf-text-xs); }
.compact { padding: var(--jf-space-2) 0; }
.rows__main { flex: 1; }
.bulkbar { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1); padding: var(--jf-space-1) var(--jf-space-1-5); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); border: 1px solid var(--jf-color-primary); }
.bulkbar__count { font-weight: var(--jf-weight-semibold); margin-right: var(--jf-space-1); font-size: var(--jf-text-sm); }
.bulkbar__clear { margin-left: auto; }
.label-link { display: inline-flex; align-items: center; gap: 6px; text-decoration: none; }
.set-chip { display: inline-flex; align-items: center; gap: 4px; min-height: 2rem; padding: 0 var(--jf-space-1); border: 1px solid var(--jf-color-border); border-radius: 999px; background: var(--jf-color-ground); color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-xs); cursor: pointer; white-space: nowrap; }
.set-chip:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.field { display: grid; gap: 4px; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.pick { display: grid; gap: var(--jf-space-1-5); }
.search { display: flex; align-items: center; gap: var(--jf-space-1); min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1-5); border: 1px solid var(--p-form-field-border-color); border-radius: var(--jf-radius-md); background: var(--p-form-field-background); color: var(--jf-color-text-muted); }
.search input { border: 0; background: transparent; color: var(--jf-color-text); font: inherit; width: 100%; }
.search input:focus { outline: 0; }
.search:focus-within { outline: var(--jf-focus-ring); outline-offset: 2px; }
.free { list-style: none; margin: 0; padding: 0; max-height: 50vh; overflow: auto; display: grid; gap: var(--jf-space-0-5); }
.free__item { width: 100%; display: grid; gap: 2px; min-height: var(--jf-touch-target); padding: var(--jf-space-1) var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; text-align: left; cursor: pointer; }
.free__item:hover { border-color: var(--jf-color-primary); }
.free__item:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
:deep(.asset-drawer) { width: min(32rem, 100vw); }
</style>
