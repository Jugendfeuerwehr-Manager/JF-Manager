<template>
  <div class="overview">
    <StateView v-if="state" :kind="state" @retry="load" />
    <template v-else-if="data">
      <section aria-labelledby="todo-title" class="block">
        <h2 id="todo-title">Heute zu tun</h2>
        <div class="todos">
          <RouterLink v-for="todo in todos" :key="todo.key" :to="todo.to" class="todo" :class="`todo--${todo.tone}`">
            <span class="todo__label">{{ todo.label }}</span>
            <span class="todo__value">{{ todo.value }}</span>
            <span class="todo__hint">{{ todo.hint }}</span>
            <span class="todo__action">{{ todo.action }} <i class="pi pi-arrow-right" aria-hidden="true"></i></span>
          </RouterLink>
        </div>
      </section>

      <EquipmentExplainer current="equipment" />

      <section aria-labelledby="groups-title" class="block">
        <div class="block__head">
          <h2 id="groups-title">Gerätegruppen</h2>
          <span class="muted">{{ formatCount(data.total) }} Stücke im Dienst</span>
        </div>
        <div class="groups">
          <RouterLink v-for="group in data.groups" :key="group.code" :to="{ name: 'equipment-stock', query: { group: group.code } }" class="group">
            <span class="group__head">
              <span class="group__code" aria-hidden="true">{{ group.code }}</span>
              <span class="group__text">
                <span class="group__name">{{ group.name }}</span>
                <span class="muted">{{ formatCount(group.total) }} Stücke · {{ group.kind_display }}</span>
              </span>
            </span>
            <span class="bar" role="img" :aria-label="barLabel(group)">
              <span class="bar__ok" :style="{ width: share(group.total - group.defect - group.workshop, group.total) }"></span>
              <span class="bar__bad" :style="{ width: share(group.defect, group.total) }"></span>
              <span class="bar__shop" :style="{ width: share(group.workshop, group.total) }"></span>
            </span>
            <span class="group__due" :class="dueTone(group)">{{ dueText(group) }}</span>
          </RouterLink>
        </div>
        <p class="legend muted">
          <span><span class="dot dot--ok" aria-hidden="true"></span>einsatzbereit</span>
          <span><span class="dot dot--bad" aria-hidden="true"></span>defekt</span>
          <span><span class="dot dot--shop" aria-hidden="true"></span>in der Werkstatt</span>
        </p>
      </section>

      <div class="columns">
        <section aria-labelledby="vehicles-title" class="card">
          <div class="block__head">
            <h2 id="vehicles-title">Fahrzeuge</h2>
            <RouterLink :to="{ name: 'equipment-vehicles' }">Alle Fahrzeuge</RouterLink>
          </div>
          <p v-if="!data.vehicles.length" class="muted">Keine Fahrzeuge erfasst.</p>
          <RouterLink v-for="vehicle in data.vehicles" :key="vehicle.id" :to="{ name: 'equipment-vehicles', query: { id: String(vehicle.id) } }" class="row">
            <span class="row__text">
              <span class="row__title">{{ vehicle.name }}</span>
              <span class="muted mono">{{ [vehicle.plate, `${vehicle.loaded} Stücke verladen`].filter(Boolean).join(' · ') }}</span>
            </span>
            <span class="pill" :class="vehicle.overdue ? 'pill--bad' : vehicle.due30 ? 'pill--soon' : 'pill--ok'">
              {{ vehicle.overdue ? `${vehicle.overdue} überfällig` : vehicle.due30 ? `${vehicle.due30} fällig` : 'im Plan' }}
            </span>
          </RouterLink>
        </section>

        <section aria-labelledby="recent-title" class="card">
          <h2 id="recent-title">Zuletzt</h2>
          <p v-if="!data.recent.length" class="muted">Noch keine Einträge.</p>
          <ul class="feed">
            <li v-for="(entry, index) in data.recent" :key="index">
              <span class="dot" :class="`dot--${feedTone(entry)}`" aria-hidden="true"></span>
              <span class="row__text">
                <RouterLink :to="{ name: 'equipment-stock', query: { asset: String(entry.asset.id) } }" class="feed__asset">{{ entry.asset.name }}</RouterLink>
                <span>{{ entry.text }}</span>
                <span class="muted">{{ formatWhen(entry.at) }}<template v-if="entry.by"> · {{ entry.by }}</template></span>
              </span>
            </li>
          </ul>
        </section>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink, type RouteLocationRaw } from 'vue-router'
import StateView, { stateForError, type StateKind } from '@/components/common/StateView.vue'
import EquipmentExplainer from '@/components/equipment/EquipmentExplainer.vue'
import { equipmentApi } from '@/api/equipment'
import { classifyApiError } from '@/utils/apiError'
import type { EquipmentOverview } from '@/types/equipment'
import { formatDay } from '@/utils/equipmentDue'

type Group = EquipmentOverview['groups'][number]
const data = ref<EquipmentOverview | null>(null)
const state = ref<StateKind | null>('loading')

async function load() {
  state.value = 'loading'
  try {
    data.value = (await equipmentApi.overview()).data
    state.value = null
  } catch (error) {
    state.value = stateForError(classifyApiError(error))
  }
}
onMounted(load)

const formatCount = (n: number) => n.toLocaleString('de-DE')
const share = (part: number, total: number) => (total ? `${Math.max(0, (part / total) * 100)}%` : '0%')

interface Todo { key: string; label: string; value: string; hint: string; action: string; to: RouteLocationRaw; tone: string }
const todos = computed<Todo[]>(() => {
  const byKey = Object.fromEntries((data.value?.todos ?? []).map((t) => [t.key, t]))
  const list: Todo[] = []
  if (data.value?.can_see_dues) {
    const overdue = byKey.overdue?.count ?? 0
    const gas = byKey.overdue?.hint_count ?? 0
    list.push({
      key: 'overdue', label: 'Prüfungen überfällig', value: String(overdue), tone: overdue ? 'bad' : 'calm',
      hint: overdue ? (gas ? `davon ${gas} Atemschutz` : 'sofort prüfen') : 'nichts überfällig',
      action: 'Prüffristen öffnen', to: { name: 'equipment-due', query: { bucket: 'overdue' } },
    })
    const soon = byKey['7']?.count ?? 0
    list.push({
      key: '7', label: 'Fällig in 7 Tagen', value: String(soon), tone: soon ? 'soon' : 'calm',
      hint: 'Laufzettel nach Standort drucken', action: 'Laufzettel', to: { name: 'equipment-due', query: { bucket: '7', group_by: 'location' } },
    })
  }
  const broken = byKey.broken?.count ?? 0
  const stale = byKey.broken?.hint_count ?? 0
  list.push({
    key: 'broken', label: 'Defekt oder in Werkstatt', value: String(broken), tone: 'calm',
    hint: stale ? `${stale} seit über 30 Tagen unverändert` : 'alles in Bewegung',
    action: 'Nachfassen', to: { name: 'equipment-stock', query: { status: 'defect,workshop' } },
  })
  const retire = byKey.retire?.count ?? 0
  list.push({
    key: 'retire', label: 'Aussonderung fällig', value: String(retire), tone: 'calm',
    hint: 'Datum oder Wäschen erreicht', action: 'Prüfen und aussondern', to: { name: 'equipment-stock', query: { retire_due: '1' } },
  })
  return list
})

function dueText(group: Group) {
  if (group.overdue == null) return group.defect ? `${group.defect} defekt` : ''
  if (group.overdue) return `${group.overdue} überfällig`
  if (group.due30) return `${group.due30} fällig in 30 Tagen`
  return 'alles im Plan'
}
function dueTone(group: Group) {
  if (group.overdue) return 'tone-bad'
  if (group.due30) return 'tone-soon'
  return 'tone-ok'
}
function barLabel(group: Group) {
  return `${group.total - group.defect - group.workshop} einsatzbereit, ${group.defect} defekt, ${group.workshop} in der Werkstatt`
}
function feedTone(entry: EquipmentOverview['recent'][number]) {
  if (entry.kind === 'retired') return 'muted'
  if (entry.kind === 'created') return 'info'
  return entry.result === 'failed' ? 'bad' : 'ok'
}
function formatWhen(value: string) {
  const day = value.slice(0, 10)
  const today = new Date().toISOString().slice(0, 10)
  if (day === today && value.length > 10) return `heute ${new Date(value).toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' })}`
  return formatDay(day)
}
</script>

<style scoped>
.overview { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-3); }
.block { display: grid; gap: var(--jf-space-1-5); }
.block h2, .card h2 { margin: 0; font-size: var(--jf-text-lg); }
.block__head { display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: var(--jf-space-1); }
.muted { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.mono { font-family: ui-monospace, Consolas, monospace; }
.todos { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(14rem, 100%), 1fr)); gap: var(--jf-space-1-5); }
.todo { display: grid; gap: var(--jf-space-0-5); padding: var(--jf-space-2); border-radius: var(--jf-radius-lg); border: 1px solid var(--jf-color-border); background: var(--jf-color-card); color: var(--jf-color-text); text-decoration: none; }
.todo:hover { border-color: var(--jf-color-primary); }
.todo:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.todo__label { font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.todo__value { font-size: 2.25rem; font-weight: var(--jf-weight-bold); line-height: 1.1; }
.todo__hint { font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
.todo__action { margin-top: var(--jf-space-0-5); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); color: var(--jf-color-primary); }
.todo--bad { border-color: var(--jf-color-danger); background: var(--jf-color-danger-surface); }
.todo--bad .todo__value { color: var(--jf-color-danger); }
.todo--soon { border-color: var(--jf-color-warning); background: var(--jf-color-warning-surface); }
.groups { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(15rem, 100%), 1fr)); gap: var(--jf-space-1-5); }
.group { display: grid; gap: var(--jf-space-1); padding: var(--jf-space-2); border-radius: var(--jf-radius-lg); border: 1px solid var(--jf-color-border); background: var(--jf-color-card); color: var(--jf-color-text); text-decoration: none; }
.group:hover { border-color: var(--jf-color-primary); }
.group:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.group__head { display: flex; align-items: center; gap: var(--jf-space-1-5); min-width: 0; }
.group__code { flex: none; width: 2.5rem; height: 2.5rem; border-radius: var(--jf-radius-md); background: var(--jf-color-ground); display: inline-flex; align-items: center; justify-content: center; font: 700 0.75rem ui-monospace, Consolas, monospace; color: var(--jf-color-text-muted); }
.group__text { display: grid; gap: 2px; min-width: 0; }
.group__name { font-weight: var(--jf-weight-semibold); }
.bar { display: flex; height: 8px; border-radius: 4px; overflow: hidden; background: var(--jf-color-border); }
.bar__ok { background: var(--jf-color-success); }
.bar__bad { background: var(--jf-color-danger); }
.bar__shop { background: var(--jf-color-warning); }
.group__due { font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.tone-bad { color: var(--jf-color-danger); }
.tone-soon { color: var(--jf-color-warning); }
.tone-ok { color: var(--jf-color-success); }
.legend { display: flex; flex-wrap: wrap; gap: var(--jf-space-2); margin: 0; font-size: var(--jf-text-xs); }
.legend span { display: inline-flex; align-items: center; gap: 6px; }
.dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; flex: none; background: var(--jf-color-text-muted); }
.dot--ok { background: var(--jf-color-success); }
.dot--bad { background: var(--jf-color-danger); }
.dot--shop { background: var(--jf-color-warning); }
.dot--info { background: var(--jf-color-info, var(--jf-color-primary)); }
.columns { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(22rem, 100%), 1fr)); gap: var(--jf-space-2); }
.card { display: grid; align-content: start; gap: var(--jf-space-1); padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
.row { display: flex; align-items: center; gap: var(--jf-space-1-5); min-height: 3.25rem; border-bottom: 1px solid var(--jf-color-border); color: var(--jf-color-text); text-decoration: none; }
.row:last-child { border-bottom: 0; }
.row:focus-visible { outline: var(--jf-focus-ring); }
.row__text { flex: 1; display: grid; gap: 2px; min-width: 0; font-size: var(--jf-text-sm); }
.row__title { font-weight: var(--jf-weight-semibold); font-size: var(--jf-text-md); }
.pill { flex: none; font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); border-radius: 999px; padding: 4px 10px; }
.pill--bad { background: var(--jf-color-danger-surface); color: var(--jf-color-danger); }
.pill--soon { background: var(--jf-color-warning-surface); color: var(--jf-color-warning); }
.pill--ok { background: var(--jf-color-success-surface); color: var(--jf-color-success); }
.feed { list-style: none; margin: 0; padding: 0; display: grid; }
.feed li { display: flex; align-items: flex-start; gap: var(--jf-space-1); padding: var(--jf-space-1) 0; border-bottom: 1px solid var(--jf-color-border); }
.feed li:last-child { border-bottom: 0; }
.feed .dot { margin-top: 6px; }
.feed__asset { font-weight: var(--jf-weight-semibold); }
</style>
