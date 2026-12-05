<template>
  <section class="block" aria-labelledby="psa-heading">
    <header class="block__header">
      <div>
        <h2 id="psa-heading">Persönliche Schutzausrüstung</h2>
        <p class="muted">Einzelstücke mit Nummer und Prüffrist – z. B. Einsatzjacke, Helm, Atemschutzmaske.</p>
      </div>
      <Button v-if="canChange" label="Stück ausgeben" icon="pi pi-arrow-right" size="small" @click="pickOpen = true" />
    </header>

    <StateView v-if="state" :kind="state" class="compact" @retry="load" />
    <ul v-else-if="assets.length" class="rows">
      <li v-for="asset in assets" :key="asset.id" class="rows__item">
        <button type="button" class="rows__main" @click="open(asset.id)">
          <span class="rows__title">{{ asset.name }}<span v-if="asset.size" class="muted"> · Gr. {{ asset.size }}</span></span>
          <span class="rows__meta"><span class="mono">{{ [asset.group.code, asset.number].filter(Boolean).join('-') }}</span> · {{ asset.group.name }}<template v-if="asset.assigned_since"> · seit {{ formatDay(asset.assigned_since) }}</template></span>
        </button>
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

    <Dialog v-model:visible="pickOpen" modal header="Stück ausgeben" :style="{ width: 'min(34rem, 96vw)' }" @show="searchFree">
      <div class="pick">
        <label class="search">
          <i class="pi pi-search" aria-hidden="true"></i>
          <input v-model="freeQuery" type="search" placeholder="Nummer, Barcode, Bezeichnung oder Größe" aria-label="Freie Stücke durchsuchen" @input="searchFreeSoon" />
        </label>
        <p class="muted">Freie, einsatzbereite Schutzkleidung. Die Ausgabe wird auch in MP-FEUER eingetragen.</p>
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
    </Dialog>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import Drawer from 'primevue/drawer'
import { useToast } from 'primevue/usetoast'
import StateView, { stateForError, type StateKind } from '@/components/common/StateView.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import AssetActions from '@/components/equipment/AssetActions.vue'
import AssetDetailPanel from '@/components/equipment/AssetDetailPanel.vue'
import DueBadge from '@/components/equipment/DueBadge.vue'
import { equipmentApi } from '@/api/equipment'
import { useAuthStore } from '@/stores/auth'
import { classifyApiError } from '@/utils/apiError'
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
    toast.add({ severity: 'error', summary: 'Ausgabe fehlgeschlagen', life: 4000 })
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
