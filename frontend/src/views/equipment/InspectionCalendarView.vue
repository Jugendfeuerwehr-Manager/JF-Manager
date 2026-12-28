<template>
  <div class="page">
    <OverviewHeader eyebrow="Werkstätten" title="Prüfkalender" subtitle="Alle Werkstätten zusammen, im gleichen Kalender wie die Übungsdienste">
      <template #actions><Button label="Zu den Werkstätten" icon="pi pi-wrench" severity="secondary" outlined @click="router.push({ name: 'workshops' })" /></template>
    </OverviewHeader>
    <StateView v-if="store.loading && !store.packages.length" kind="loading" />
    <StateView v-else-if="store.loadError" :kind="stateForError(store.loadError)" @retry="store.open()" />
    <template v-else>
      <div class="bar">
        <MonthSwitcher v-model:year="year" v-model:month="month" />
        <div class="tags" role="group" aria-label="Werkstätten">
          <button v-for="shop in shops" :key="shop.id" type="button" class="tag" :class="{ 'is-on': !hidden.includes(shop.id) }" :aria-pressed="!hidden.includes(shop.id)" @click="toggle(shop.id)">{{ shop.name }}</button>
        </div>
        <p class="legend"><span class="legend__plan"><i class="pi pi-calendar" aria-hidden="true"></i> Termin</span><span class="legend__due"><i class="pi pi-flag" aria-hidden="true"></i> Frist</span><span><i class="pi pi-users" aria-hidden="true"></i> Dienst</span></p>
      </div>
      <div class="layout">
        <div class="cal">
          <MonthGrid
            :year="year" :month="month" :entries="byDay" :entry-key="(entry) => entry.key" :label="`Prüftermine im ${monthLabel(year, month)}`"
            :noun="['Eintrag', 'Einträge']" empty-label="kein Eintrag" :droppable="mayPlan" @open-day="pickDay" @drop-day="drop"
          >
            <template #entry="{ entry }">
              <span v-if="!entry.item" class="service" :title="entry.title"><i class="pi pi-users" aria-hidden="true"></i> {{ entry.title }}</span>
              <MonthEntry
                v-else :title="entry.title" :detail="entry.detail" :label="entry.label" :icon="entry.due ? 'pi pi-flag' : 'pi pi-calendar'" :tone="entry.late ? 'overdue' : 'planned'"
                :class="{ due: entry.due }" :draggable="mayPlan ? 'true' : undefined" @dragstart="dragged = entry.item" @dragend="dragged = null" @click.stop="choose(entry.item)"
              />
            </template>
          </MonthGrid>
        </div>
        <aside class="side">
          <section class="card" aria-labelledby="open-title">
            <div><h2 id="open-title">Noch ohne Termin</h2><p class="muted">{{ mayPlan ? 'Paket wählen, dann Vorschlag oder Tag antippen' : 'Prüfungen und Aufträge, die noch niemand eingeplant hat' }}</p></div>
            <ul v-if="unplanned.length" class="list">
              <li v-for="item in unplanned" :key="item.key">
                <button type="button" class="package" :class="{ 'is-on': item.key === current?.key }" :aria-pressed="item.key === current?.key" @click="choose(item)">
                  <strong>{{ packageTitle(item) }}</strong>
                  <span :class="urgency(item, store.today).late ? 'late' : 'muted'">{{ pieces(item.orders.length) }}, {{ urgency(item, store.today).text }}</span>
                </button>
              </li>
            </ul>
            <p v-else class="muted">Alles ist eingeplant.</p>
          </section>
          <section v-if="current" ref="detail" class="card" tabindex="-1" aria-labelledby="chosen-title">
            <div><h2 id="chosen-title">{{ packageTitle(current) }}</h2><p class="muted">{{ pieces(current.orders.length) }}, {{ current.workshop.name }}</p></div>
            <dl><dt>Frist</dt><dd>{{ current.due_date ? longDay(current.due_date) : 'keine' }}</dd><dt>Termin</dt><dd>{{ isScheduled(current) ? longDay(current.planned_for!) : 'noch keiner' }}</dd></dl>
            <p v-if="warning" class="warning" role="note"><i class="pi pi-exclamation-triangle" aria-hidden="true"></i> {{ warning }}</p>
            <template v-if="mayPlan">
              <Button :label="`Vorschlag: ${longDay(suggestion)}`" icon="pi pi-calendar-plus" :loading="store.busy" @click="plan(suggestion)" />
              <label class="date">Anderer Tag<input type="date" :value="isScheduled(current) ? current.planned_for : ''" :min="store.today" @change="plan(($event.target as HTMLInputElement).value || null)" /></label>
              <p class="muted">Du kannst auch einen Tag im Kalender antippen oder die Karte ziehen. Die Frist bleibt dabei unverändert.</p>
            </template>
            <p v-if="store.error" class="late" role="alert">{{ store.error }}</p>
            <div class="buttons">
              <Button label="Zur Werkstatt" severity="secondary" outlined @click="router.push({ name: 'workshop-board', params: { id: current.workshop.id } })" />
              <Button v-if="mayInspect && current.inspection_code" label="Prüfen" icon="pi pi-check-square" severity="secondary" outlined @click="inspect" />
            </div>
            <p v-if="mayInspect && current.inspection_code" class="muted">Prüft eine Fremdfirma, lies ihren Bericht danach <RouterLink :to="{ name: 'equipment-report-import' }">als PDF ein</RouterLink>.</p>
          </section>
        </aside>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import Button from 'primevue/button'
import { useToast } from 'primevue/usetoast'
import MonthEntry from '@/components/common/calendar/MonthEntry.vue'
import MonthGrid from '@/components/common/calendar/MonthGrid.vue'
import MonthSwitcher from '@/components/common/calendar/MonthSwitcher.vue'
import StateView, { stateForError } from '@/components/common/StateView.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import { useAuthStore } from '@/stores/auth'
import { useWorkPackagesStore } from '@/stores/workPackages'
import type { WorkPackage } from '@/types/equipment'
import { monthCells, monthLabel, toIsoDate, type MonthCell } from '@/utils/calendarLayout'
import { isScheduled, pieces, suggestDay, urgency } from '@/utils/workPackages'

interface Entry { key: string; title: string; detail: string; label: string; due: boolean; late: boolean; item: WorkPackage | null }

const router = useRouter()
const toast = useToast()
const auth = useAuthStore()
const store = useWorkPackagesStore()
const mayInspect = computed(() => auth.hasPerm('equipment.add_assetinspection'))
const mayPlan = computed(() => mayInspect.value || auth.hasPerm('equipment.change_asset'))
const now = new Date()
const year = ref(now.getFullYear())
const month = ref(now.getMonth())
const hidden = ref<number[]>([])
const key = ref('')
const dragged = ref<WorkPackage | null>(null)
const detail = ref<HTMLElement | null>(null)

const shops = computed(() => [...new Map(store.packages.map((item) => [item.workshop.id, item.workshop])).values()])
const shown = computed(() => store.packages.filter((item) => !hidden.value.includes(item.workshop.id)))
const unplanned = computed(() => shown.value.filter((item) => !isScheduled(item)))
const current = computed(() => shown.value.find((item) => item.key === key.value) ?? null)
const suggestion = computed(() => (current.value ? suggestDay(current.value, store.packages, store.today) : store.today))
const warning = computed(() => {
  const item = current.value
  if (!item?.due_date) return ''
  if (item.due_date < store.today) return isScheduled(item) ? 'Die Frist ist schon vorbei.' : 'Überfällig und noch nicht eingeplant.'
  return isScheduled(item) && item.planned_for! > item.due_date ? 'Der Termin liegt nach der Frist.' : ''
})

const packageTitle = (item: WorkPackage) => (item.article ? `${item.article}: ${item.title}` : item.title)
const longDay = (iso: string) => new Date(`${iso}T00:00:00`).toLocaleDateString('de-DE', { weekday: 'short', day: '2-digit', month: '2-digit', year: 'numeric' })
const toggle = (id: number) => { hidden.value = hidden.value.includes(id) ? hidden.value.filter((other) => other !== id) : [...hidden.value, id] }

const byDay = computed(() => {
  const days: Record<string, Entry[]> = {}
  const add = (iso: string, entry: Entry) => (days[iso] ??= []).push(entry)
  for (const service of store.services) {
    const title = service.topic || 'Dienst'
    add(toIsoDate(new Date(service.start)), { key: `s${service.id}`, title, detail: '', label: title, due: false, late: false, item: null })
  }
  for (const item of shown.value) {
    const title = item.article || item.title
    const count = pieces(item.orders.length)
    const late = urgency(item, store.today).late
    if (isScheduled(item)) add(item.planned_for!, { key: `t${item.key}`, title, detail: count, label: `Termin: ${packageTitle(item)}, ${count}`, due: false, late, item })
    if (item.due_date) add(item.due_date, { key: `f${item.key}`, title, detail: count, label: `Frist: ${packageTitle(item)}, ${count}`, due: true, late: item.due_date < store.today, item })
  }
  return days
})

async function choose(item: WorkPackage) {
  key.value = item.key
  await nextTick()
  if (window.innerWidth < 1100) detail.value?.scrollIntoView?.({ behavior: 'smooth', block: 'start' })
}
async function plan(day: string | null, item = current.value) {
  if (!item) return
  const orders = item.orders.map((order) => order.id)
  if (!(await store.plan(orders, day))) return
  key.value = store.packages.find((entry) => entry.orders.some((order) => orders.includes(order.id)))?.key ?? ''
  toast.add({ severity: 'success', summary: day ? `${packageTitle(item)}: ${longDay(day)}` : 'Termin entfernt', life: 2500 })
}
/** A tapped day plans the chosen package; without one it shows the first package of that day. */
function pickDay(cell: MonthCell) {
  if (current.value && !isScheduled(current.value) && mayPlan.value) return void plan(cell.iso)
  const first = byDay.value[cell.iso]?.find((entry) => entry.item)
  if (first?.item) void choose(first.item)
}
function drop(iso: string) {
  const item = dragged.value
  dragged.value = null
  if (item) void plan(iso, item)
}
function inspect() {
  if (!current.value) return
  void router.push({ name: 'workshop-series', query: { stuecke: current.value.orders.map((order) => order.asset.id).join(','), art: current.value.inspection_code, werkstatt: String(current.value.workshop.id) } })
}

watch([year, month], () => {
  if (!auth.hasPerm('servicebook.view_service')) return
  const cells = monthCells(year.value, month.value)
  void store.fetchServices(cells[0]!.iso, cells.at(-1)!.iso)
}, { immediate: true })
onMounted(() => void store.open())
</script>

<style scoped>
.page { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-2); }
.bar, .tags, .legend, .buttons { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1); }
.bar { justify-content: space-between; gap: var(--jf-space-1) var(--jf-space-2); }
.legend { gap: var(--jf-space-1-5); margin: 0; font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
.legend__due { color: var(--jf-color-danger); }
.legend__plan { color: var(--jf-color-text); }
.tag { min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1-5); border: 1px solid var(--jf-color-text-muted); border-radius: var(--jf-radius-md); background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); cursor: pointer; }
.tag.is-on, .package.is-on { border-color: var(--jf-color-primary); background: var(--jf-color-selected); }
.tag.is-on { color: var(--jf-color-selected-text); font-weight: var(--jf-weight-semibold); }
.tag:focus-visible, .package:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.layout { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-2); align-items: start; }
.cal { container: month-calendar / inline-size; min-width: 0; }
.cal :deep(.session-pill.due) { background: transparent; border-top: 2px dashed currentcolor; border-left-color: transparent; }
.service { display: block; overflow: hidden; color: var(--jf-color-text-muted); font-size: var(--jf-text-xs); text-overflow: ellipsis; white-space: nowrap; }
.side { display: grid; gap: var(--jf-space-2); min-width: 0; }
.card { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-1-5); padding: 1.25rem; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); scroll-margin-top: 5rem; }
.card:focus { outline: none; }
h2 { margin: 0; font-size: var(--jf-text-lg); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.late { margin: 0; color: var(--jf-color-danger); font-size: var(--jf-text-sm); }
.list { list-style: none; margin: 0; padding: 0; display: grid; gap: var(--jf-space-1); max-height: 24rem; overflow-y: auto; }
.package { display: grid; gap: 2px; width: 100%; padding: var(--jf-space-1) var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); text-align: left; cursor: pointer; }
dl { display: grid; grid-template-columns: 4.5rem 1fr; gap: var(--jf-space-0-5) var(--jf-space-1); margin: 0; font-size: var(--jf-text-sm); }
dt { color: var(--jf-color-text-muted); }
dd { margin: 0; font-weight: var(--jf-weight-semibold); }
.warning { margin: 0; padding: var(--jf-space-1) var(--jf-space-1-5); border-radius: var(--jf-radius-md); background: var(--jf-color-danger-surface); color: var(--jf-color-danger); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.card a { color: var(--jf-color-primary); }
.date { display: grid; gap: var(--jf-space-0-5); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.date input { min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; }
@media (min-width: 1200px) { .layout { grid-template-columns: minmax(0, 1fr) 21rem; } }
</style>
