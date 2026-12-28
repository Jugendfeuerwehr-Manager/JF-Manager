<template>
  <section class="card" aria-labelledby="sets-title">
    <div class="head">
      <div>
        <h2 id="sets-title">Sets</h2>
        <p class="muted">Stücke, die zusammen ausgegeben, zurückgenommen und geprüft werden. Antippen zum Bearbeiten, Tauschen, Ausgeben oder Prüfen.</p>
      </div>
      <Button v-if="canChange" label="Neues Set" icon="pi pi-plus" size="small" @click="openCreate" />
    </div>

    <div class="filters">
      <IconField class="search">
        <InputIcon class="pi pi-search" />
        <InputText v-model="query" placeholder="Name, Barcode, Stück oder Träger" aria-label="Sets durchsuchen" />
      </IconField>
      <SelectButton v-model="filter" :options="filters" option-label="label" option-value="value" :allow-empty="false" aria-label="Sets filtern" />
    </div>

    <StateView v-if="state" :kind="state" @retry="load" />
    <p v-else-if="!sets.length" class="muted">Noch keine Sets. Im Bestand oder beim Mitglied mehrere Stücke markieren und „Set bilden …“ wählen – oder hier „Neues Set“.</p>
    <p v-else-if="!shown.length" class="muted">Kein Set passt zur Suche.</p>
    <ul v-else class="sets">
      <li v-for="s in shown" :key="s.id">
        <button type="button" class="set" @click="openId = s.id">
          <span class="set__main">
            <span class="set__name">{{ s.name }} <span v-if="s.barcode" class="mono">{{ s.barcode }}</span></span>
            <span class="muted small">{{ s.members.length }} Stücke · {{ groupsOf(s) }}</span>
          </span>
          <span class="set__carrier">
            <i :class="carrierOf(s) ? 'pi pi-user' : 'pi pi-box'" aria-hidden="true"></i>
            {{ carrierOf(s) || 'im Lager' }}
          </span>
          <span class="set__state">
            <Tag v-if="problems(s)" severity="danger" :value="`${problems(s)} defekt/Werkstatt`" />
            <DueBadge v-if="due(s)" :date="due(s)!.date" :bucket="due(s)!.bucket" />
          </span>
        </button>
      </li>
    </ul>

    <AssetSetDialog v-if="openId" :visible="true" :set-id="openId" @update:visible="(v) => { if (!v) closeSet() }" @changed="load" />

    <AppDialog v-model:visible="createOpen" header="Neues Set" :style="{ width: 'min(32rem, 96vw)' }">
      <form class="form" @submit.prevent="create">
        <label class="field"><span>Name</span><InputText v-model="newName" maxlength="100" placeholder="z. B. Atemschutz-Set 3" /></label>
        <label class="field"><span>Barcode des Sets</span><InputText v-model="newBarcode" maxlength="60" placeholder="optional" /></label>
        <div class="row">
          <label class="field grow"><span>Stück scannen oder Nummer eingeben</span>
            <InputText v-model="pieceCode" autocomplete="off" placeholder="z. B. GSO-0012" @keydown.enter.prevent="addPiece" />
          </label>
          <Button type="button" label="Dazu" icon="pi pi-plus" severity="secondary" size="small" :disabled="!pieceCode.trim()" :loading="busy" @click="addPiece" />
        </div>
        <ul v-if="pieces.length" class="pieces" aria-label="Stücke im neuen Set">
          <li v-for="p in pieces" :key="p.id">
            <span>{{ p.name }} <span class="mono">{{ p.number }}</span></span>
            <Button icon="pi pi-times" text rounded size="small" severity="secondary" :aria-label="`${p.name} entfernen`" @click="pieces = pieces.filter((x) => x.id !== p.id)" />
          </li>
        </ul>
        <p class="muted small">Mindestens zwei Stücke. Schneller geht es oft im Bestand: Stücke markieren und „Set bilden …“.</p>
        <div class="buttons">
          <Button type="submit" label="Set anlegen" :disabled="!newName.trim() || pieces.length < 2" :loading="busy" />
          <Button type="button" label="Abbrechen" text severity="secondary" @click="createOpen = false" />
        </div>
      </form>
    </AppDialog>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'
import AppDialog from '@/components/common/AppDialog.vue'
import IconField from 'primevue/iconfield'
import InputIcon from 'primevue/inputicon'
import InputText from 'primevue/inputtext'
import SelectButton from 'primevue/selectbutton'
import Tag from 'primevue/tag'
import { useToast } from 'primevue/usetoast'
import { linkedId, useLinkedRecord } from '@/composables/useLinkedRecord'
import StateView, { stateForError, type StateKind } from '@/components/common/StateView.vue'
import AssetSetDialog from '@/components/equipment/AssetSetDialog.vue'
import DueBadge from '@/components/equipment/DueBadge.vue'
import { equipmentApi } from '@/api/equipment'
import { useAuthStore } from '@/stores/auth'
import type { AssetSetData, NextDue } from '@/types/equipment'
import { classifyApiError, getApiErrorMessage } from '@/utils/apiError'

const route = useRoute()
const router = useRouter()
const toast = useToast()
const canChange = useAuthStore().hasPerm('equipment.change_asset')
const sets = ref<AssetSetData[]>([])
const state = ref<StateKind | null>('loading')
const query = ref('')
const filter = ref<'all' | 'issued' | 'stored' | 'attention'>('all')
const filters = [
  { value: 'all', label: 'Alle' },
  { value: 'issued', label: 'Ausgegeben' },
  { value: 'stored', label: 'Im Lager' },
  { value: 'attention', label: 'Handlungsbedarf' },
]
const openId = ref<number | null>(linkedId(route.query.set))
useLinkedRecord('set', () => openId.value, (id) => { openId.value = id })
function closeSet() {
  openId.value = null
  // Otherwise the same link would not open the set a second time.
  if (route.query.set) void router.replace({ query: { ...route.query, set: undefined } })
}

async function load() {
  try {
    sets.value = (await equipmentApi.sets()).data
    state.value = null
  } catch (error) {
    state.value = stateForError(classifyApiError(error))
  }
}

const carrierOf = (s: AssetSetData) => [...new Set(s.members.map((m) => m.member?.name ?? m.vehicle?.name).filter(Boolean))].join(', ')
const groupsOf = (s: AssetSetData) => [...new Set(s.members.map((m) => m.group.name))].join(', ')
const problems = (s: AssetSetData) => s.members.filter((m) => m.status === 'defect' || m.status === 'workshop').length
const BUCKET_ORDER = ['overdue', '7', '30', '90', 'later']
function due(s: AssetSetData): NextDue | null {
  const all = s.members.map((m) => m.next_due).filter((d): d is NextDue => Boolean(d))
  return all.sort((a, b) => a.date.localeCompare(b.date))[0] ?? null
}
const urgent = (s: AssetSetData) => {
  const d = due(s)
  return Boolean(problems(s) || (d && BUCKET_ORDER.indexOf(d.bucket) <= 1))
}

const shown = computed(() => {
  const q = query.value.trim().toLowerCase()
  return sets.value
    .filter((s) => {
      if (filter.value === 'issued' && !carrierOf(s)) return false
      if (filter.value === 'stored' && carrierOf(s)) return false
      if (filter.value === 'attention' && !urgent(s)) return false
      if (!q) return true
      const hay = [s.name, s.barcode, carrierOf(s), ...s.members.flatMap((m) => [m.name, m.number, m.barcode])].join(' ').toLowerCase()
      return hay.includes(q)
    })
    .sort((a, b) => a.name.localeCompare(b.name, 'de'))
})

// --- Neues Set ---------------------------------------------------------------------------------
const createOpen = ref(false)
const busy = ref(false)
const newName = ref('')
const newBarcode = ref('')
const pieceCode = ref('')
const pieces = ref<{ id: number; name: string; number: string }[]>([])
function openCreate() {
  newName.value = ''
  newBarcode.value = ''
  pieceCode.value = ''
  pieces.value = []
  createOpen.value = true
}
async function addPiece() {
  const code = pieceCode.value.trim()
  if (!code) return
  busy.value = true
  try {
    const { data } = await equipmentApi.lookup(code)
    if (data.bundle) toast.add({ severity: 'warn', summary: `${data.name} gehört schon zum Set „${data.bundle.name}“`, life: 4000 })
    else if (!pieces.value.some((p) => p.id === data.id)) pieces.value.push({ id: data.id, name: data.name, number: data.number })
    pieceCode.value = ''
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht gefunden', detail: getApiErrorMessage(error, 'Kein Stück mit diesem Code.'), life: 8000 })
  } finally {
    busy.value = false
  }
}
async function create() {
  busy.value = true
  try {
    const { data } = await equipmentApi.createSet({ name: newName.value.trim(), barcode: newBarcode.value.trim(), assets: pieces.value.map((p) => p.id) })
    createOpen.value = false
    toast.add({ severity: 'success', summary: `Set „${data.name}“ angelegt`, life: 3000 })
    await load()
    openId.value = data.id
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht angelegt', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 8000 })
  } finally {
    busy.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.card { display: grid; gap: var(--jf-space-1-5); padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
.head { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); justify-content: space-between; align-items: flex-start; }
.head h2 { margin: 0; font-size: var(--jf-text-lg); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.small { font-size: var(--jf-text-xs); }
.filters { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); align-items: center; }
.search { flex: 1 1 16rem; }
.search :deep(input) { width: 100%; }
.sets { list-style: none; margin: 0; padding: 0; display: grid; gap: var(--jf-space-0-5); }
.set { width: 100%; display: grid; grid-template-columns: minmax(0, 2fr) minmax(0, 1fr) auto; gap: var(--jf-space-1); align-items: center; min-height: 3.25rem; padding: var(--jf-space-1) var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; text-align: left; cursor: pointer; }
.set:hover { background: var(--surface-hover); }
.set:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
@media (max-width: 640px) { .set { grid-template-columns: minmax(0, 1fr); } }
.set__main { display: grid; min-width: 0; }
.set__name { font-weight: var(--jf-weight-semibold); }
.set__carrier { display: inline-flex; gap: 6px; align-items: center; font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
.set__state { display: inline-flex; gap: var(--jf-space-0-5); flex-wrap: wrap; justify-content: flex-end; }
.mono { font-family: ui-monospace, Consolas, monospace; font-weight: normal; font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
.form { display: grid; gap: var(--jf-space-1-5); }
.row { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); align-items: flex-end; }
.field { display: grid; gap: 4px; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.field :deep(input) { width: 100%; }
.grow { flex: 1 1 12rem; }
.pieces { list-style: none; margin: 0; padding: 0; display: grid; }
.pieces li { display: flex; justify-content: space-between; align-items: center; border-top: 1px solid var(--jf-color-border); font-size: var(--jf-text-sm); }
.buttons { display: flex; gap: var(--jf-space-1); }
</style>
