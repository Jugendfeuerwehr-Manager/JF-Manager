<template>
  <StateView v-if="store.loading && !store.packages.length" kind="loading" />
  <StateView v-else-if="store.loadError" :kind="stateForError(store.loadError)" @retry="store.open(workshop)" />
  <StateView v-else-if="!sorted.length" kind="empty" title="Nichts zu tun" message="In dieser Werkstatt liegt gerade kein Auftrag." />
  <div v-else class="packages">
    <section class="card" aria-labelledby="packages-title">
      <div><h2 id="packages-title">Arbeitspakete</h2><p class="muted">Dringendes zuerst</p></div>
      <div class="filter" role="group" aria-label="Nach Station filtern">
        <button type="button" class="tag" :class="{ 'is-on': station === null }" :aria-pressed="station === null" @click="station = null">Alle</button>
        <button v-for="entry in counts" :key="entry.id" type="button" class="tag" :class="{ 'is-on': station === entry.id }" :aria-pressed="station === entry.id" @click="station = entry.id">{{ entry.name }} {{ entry.count }}</button>
      </div>
      <ul class="list">
        <li v-for="item in shown" :key="item.key">
          <button type="button" class="package" :class="{ 'is-on': item.key === current?.key }" :aria-pressed="item.key === current?.key" @click="select(item)">
            <span class="package__title">{{ item.title }}<template v-if="item.article && item.source === 'due'">, {{ item.article }}</template></span>
            <strong class="package__count">{{ pieces(item.orders.length) }}</strong>
            <span class="muted">{{ stations[currentStation(item.orders, stations)]?.name }}</span>
            <span class="package__when" :class="{ late: urgency(item, store.today).late }">{{ urgency(item, store.today).text }}</span>
          </button>
        </li>
      </ul>
    </section>

    <section v-if="current" ref="detail" class="card" tabindex="-1" aria-labelledby="package-title">
      <div>
        <h2 id="package-title" class="big">{{ current.title }}</h2>
        <p class="muted">{{ explain }}</p>
      </div>
      <ol class="steps" aria-label="Stationen">
        <li v-for="(entry, index) in stations" :key="entry.id" :class="{ done: index < step, now: index === step }" :aria-current="index === step ? 'step' : undefined">
          <i v-if="index < step" class="pi pi-check" aria-hidden="true"></i>{{ entry.name }}
        </li>
      </ol>
      <ul class="rows">
        <li v-for="order in current.orders" :key="order.id">
          <Checkbox v-model="chosen" :value="order.id" :input-id="`order-${order.id}`" :disabled="!mayWork" />
          <label :for="`order-${order.id}`" class="rows__name"><strong>{{ assetLabel(order.asset) }}</strong><span class="muted">{{ rowNote(order) }}</span></label>
          <Button v-if="mayChange && order.asset.vehicle && !order.replacement && order.asset.status !== 'ready'" label="Ersatz" icon="pi pi-sync" text size="small" :aria-label="`Ersatz für ${assetLabel(order.asset)} verladen`" @click="replacing = order" />
          <Button icon="pi pi-angle-right" text rounded severity="secondary" :aria-label="`${assetLabel(order.asset)} öffnen`" @click="emit('open', order.asset.id)" />
        </li>
      </ul>
      <div v-if="mayWork" class="buttons">
        <Button v-if="proof" :label="`${pieces(selected.length)} ${selected[0]?.inspection_code ? 'prüfen' : 'prüfen oder reparieren'}`" icon="pi pi-check-square" :disabled="!selected.length" @click="inspect" />
        <Button v-if="next && !(proof && next.is_done)" :label="`${pieces(selected.length)} weiter: ${next.name}`" icon="pi pi-angle-right" :severity="proof ? 'secondary' : undefined" :outlined="proof" :disabled="!selected.length" :loading="store.busy" @click="shift(next.id)" />
        <Button v-if="previous" label="Einen Schritt zurück" severity="secondary" outlined :disabled="!selected.length || store.busy" @click="shift(previous.id)" />
        <Button v-if="cylinders.length" label="Füllen" icon="pi pi-gauge" severity="secondary" outlined @click="filling = true" />
      </div>
      <label v-if="mayWork" class="date">Termin
        <input type="date" :value="isScheduled(current) ? current.planned_for : ''" :disabled="!selected.length || store.busy" @change="plan" />
      </label>
      <p v-if="store.error" class="error" role="alert">{{ store.error }}</p>
      <p v-if="mayWork && selected.length < current.orders.length" class="muted">Abgewählte Stücke bleiben, wo sie sind.</p>
    </section>

    <ReplacementDialog v-if="replacing" :visible="!!replacing" :order="replacing" @update:visible="replacing = null" @done="emit('changed')" />
    <FillDialog v-if="filling" v-model:visible="filling" :assets="cylinders" @done="reload" />
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import StateView, { stateForError } from '@/components/common/StateView.vue'
import FillDialog from '@/components/equipment/molecules/FillDialog.vue'
import ReplacementDialog from '@/components/equipment/molecules/ReplacementDialog.vue'
import { useAuthStore } from '@/stores/auth'
import { useWorkPackagesStore } from '@/stores/workPackages'
import type { WorkOrder, WorkPackage } from '@/types/equipment'
import { assetLabel, byUrgency, currentStation, isScheduled, needsProof, pieces, urgency, type Station } from '@/utils/workPackages'

/** Work packages of one workshop: choose a package, move its pieces station by station. */
const props = defineProps<{ workshop: number; stations: Station[] }>()
const emit = defineEmits<{ open: [asset: number]; changed: [] }>()
const router = useRouter()
const auth = useAuthStore()
const store = useWorkPackagesStore()
const mayChange = computed(() => auth.hasPerm('equipment.change_asset'))
const mayWork = computed(() => mayChange.value || auth.hasPerm('equipment.add_assetinspection'))

const station = ref<number | null>(null)
const key = ref('')
const chosen = ref<number[]>([])
const detail = ref<HTMLElement | null>(null)
const replacing = ref<WorkOrder | null>(null)
const filling = ref(false)

const sorted = computed(() => byUrgency(store.packages, store.today))
const counts = computed(() =>
  props.stations
    .map((entry) => ({ id: entry.id, name: entry.name, count: store.packages.flatMap((item) => item.orders).filter((order) => order.station === entry.id).length }))
    .filter((entry) => entry.count),
)
const shown = computed(() => (station.value === null ? sorted.value : sorted.value.filter((item) => item.orders.some((order) => order.station === station.value))))
const current = computed(() => shown.value.find((item) => item.key === key.value) ?? shown.value[0] ?? null)
const selected = computed(() => current.value?.orders.filter((order) => chosen.value.includes(order.id)) ?? [])
const step = computed(() => currentStation(selected.value.length ? selected.value : (current.value?.orders ?? []), props.stations))
const next = computed(() => props.stations[step.value + 1])
const previous = computed(() => props.stations[step.value - 1])
const proof = computed(() => selected.value.some(needsProof))
const cylinders = computed(() => selected.value.map((order) => order.asset).filter((asset) => /flasche/i.test(asset.name) && asset.status !== 'defect'))
const explain = computed(() => {
  const item = current.value
  if (!item) return ''
  const vehicles = [...new Set(item.orders.filter((order) => order.asset.status !== 'ready').map((order) => order.asset.vehicle?.name).filter(Boolean))]
  const waiting = vehicles.length ? `${vehicles.join(', ')} ${vehicles.length === 1 ? 'wartet' : 'warten'} auf diese Stücke.` : ''
  return [item.orders[0]?.source_display, urgency(item, store.today).text, waiting].filter(Boolean).join(' · ')
})

function rowNote(order: WorkOrder) {
  const name = props.stations.find((entry) => entry.id === order.station)?.name
  const place = order.asset.vehicle ? [order.asset.vehicle.name, order.asset.compartment].filter(Boolean).join(', ') : order.asset.place_label
  return [name, place, order.replacement ? `Ersatz: ${assetLabel(order.replacement)}` : '', order.asset.status === 'defect' ? 'gesperrt' : ''].filter(Boolean).join(' · ')
}
async function select(item: WorkPackage) {
  key.value = item.key
  await nextTick()
  if (window.innerWidth < 900) detail.value?.scrollIntoView?.({ behavior: 'smooth', block: 'start' })
}
async function shift(target: number) {
  if (await store.move(selected.value.map((order) => order.id), target)) emit('changed')
}
async function plan(event: Event) {
  const day = (event.target as HTMLInputElement).value || null
  if (await store.plan(selected.value.map((order) => order.id), day)) emit('changed')
}
function inspect() {
  const assets = selected.value.map((order) => order.asset.id)
  if (assets.length === 1 && !selected.value[0]!.inspection_code) return emit('open', assets[0]!)
  void router.push({ name: 'workshop-series', query: { stuecke: assets.join(','), art: selected.value[0]?.inspection_code || undefined, werkstatt: String(props.workshop) } })
}
const reload = () => { void store.open(props.workshop); emit('changed') }

watch(() => current.value?.key, () => { chosen.value = current.value?.orders.map((order) => order.id) ?? [] }, { immediate: true })
watch(() => props.workshop, (id) => { station.value = null; void store.open(id) }, { immediate: true })
</script>

<style scoped>
.packages { display: grid; gap: var(--jf-space-2); align-items: start; }
.card { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-1-5); min-width: 0; padding: 1.25rem; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); scroll-margin-top: 5rem; }
.card:focus { outline: none; }
h2 { margin: 0; font-size: var(--jf-text-lg); }
.big { font-size: var(--jf-text-xl); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.filter, .buttons { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.tag { min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1-5); border: 1px solid var(--jf-color-text-muted); border-radius: var(--jf-radius-md); background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); cursor: pointer; }
.tag.is-on, .package.is-on { border-color: var(--jf-color-primary); background: var(--jf-color-selected); }
.tag.is-on { color: var(--jf-color-selected-text); font-weight: var(--jf-weight-semibold); }
.list, .rows, .steps { list-style: none; margin: 0; padding: 0; }
.list { display: grid; gap: var(--jf-space-1); }
.package { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 2px var(--jf-space-1); width: 100%; padding: var(--jf-space-1) var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); text-align: left; cursor: pointer; }
.package:focus-visible, .tag:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.package__title { font-weight: var(--jf-weight-semibold); font-size: var(--jf-text-md); }
.package__count, .package__when { text-align: right; }
.late { color: var(--jf-color-danger); font-weight: var(--jf-weight-semibold); }
.steps { display: grid; grid-template-columns: repeat(auto-fit, minmax(6.5rem, 1fr)); gap: var(--jf-space-1); }
.steps li { display: flex; align-items: center; gap: var(--jf-space-0-5); min-height: 2.25rem; padding: 0 var(--jf-space-1-5); border-radius: var(--jf-radius-sm); background: var(--jf-color-ground); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.steps .done { background: var(--jf-color-success-surface); color: var(--jf-color-success); }
.steps .now { background: var(--jf-color-selected); color: var(--jf-color-selected-text); }
.rows li { display: flex; align-items: center; gap: var(--jf-space-1); min-height: 3rem; border-top: 1px solid var(--jf-color-border); font-size: var(--jf-text-sm); }
.rows__name { flex: 1; display: grid; min-width: 0; padding-block: var(--jf-space-0-5); cursor: pointer; }
.date { display: flex; align-items: center; gap: var(--jf-space-1); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.date input { min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; }
.error { margin: 0; color: var(--jf-color-danger); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
@media (min-width: 1100px) { .packages { grid-template-columns: minmax(20rem, 5fr) minmax(0, 7fr); } }
</style>
