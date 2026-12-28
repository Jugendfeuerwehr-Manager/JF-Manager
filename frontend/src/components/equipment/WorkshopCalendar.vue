<template>
  <section class="cal" aria-label="Werkstattkalender">
    <div class="cal__bar">
      <MonthSwitcher v-model:year="year" v-model:month="month" />
      <span class="cal__hint">Termin ändern: auf einen Tag ziehen oder den Tag öffnen.</span>
    </div>

    <div v-if="lists.length" class="cal__lists">
      <details v-for="list in lists" :key="list.key" class="cal__list" :class="`cal__list--${list.key}`">
        <summary><i :class="list.icon" aria-hidden="true"></i> {{ list.title }} ({{ list.orders.length }})</summary>
        <ul class="orders">
          <li v-for="o in list.orders" :key="o.id" class="order" draggable="true" @dragstart="dragging = o" @dragend="dragging = null">
            <button type="button" class="order__main" @click="emit('open', o)">
              <span class="order__title">{{ o.asset.name }} <span class="mono">{{ code(o) }}</span></span>
              <span class="order__meta">{{ meta(o) }}</span>
            </button>
            <input type="date" class="order__date" :value="o.planned_for ?? ''" :aria-label="`Termin für ${o.asset.name} ${code(o)}`" @change="reschedule(o, $event)" />
          </li>
        </ul>
      </details>
    </div>

    <MonthGrid
      :year="year"
      :month="month"
      :entries="byDay"
      :entry-key="(o) => o.id"
      :label="`Werkstatttermine im ${monthLabel(year, month)}`"
      :noun="['Auftrag', 'Aufträge']"
      empty-label="kein Auftrag"
      droppable
      @open-day="openDay"
      @drop-day="drop"
    >
      <template #entry="{ entry: o }">
        <MonthEntry
          :title="`${o.asset.number} ${o.asset.name}`.trim()"
          :detail="o.title || stationNames[o.station]"
          :label="[`${o.asset.name} ${code(o)}`, meta(o)].join(' · ')"
          :icon="isLate(o) ? 'pi pi-exclamation-circle' : sourceIcon[o.source]"
          :tone="isLate(o) ? 'overdue' : 'planned'"
          draggable="true"
          @dragstart="dragging = o"
          @dragend="dragging = null"
          @click.stop="emit('open', o)"
        />
      </template>
    </MonthGrid>

    <AppDialog v-model:visible="dayOpen" :header="dayTitle" :style="{ width: 'min(32rem, 96vw)' }">
      <p v-if="!dayOrders.length" class="order__meta">An diesem Tag ist nichts geplant.</p>
      <ul v-else class="orders">
        <li v-for="o in dayOrders" :key="o.id" class="order">
          <button type="button" class="order__main" @click="openFromDay(o)">
            <span class="order__title">{{ o.asset.name }} <span class="mono">{{ code(o) }}</span></span>
            <span class="order__meta">{{ meta(o) }}</span>
          </button>
          <input type="date" class="order__date" :value="o.planned_for ?? ''" :aria-label="`Termin für ${o.asset.name} ${code(o)}`" @change="reschedule(o, $event)" />
        </li>
      </ul>
    </AppDialog>
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import AppDialog from '@/components/common/AppDialog.vue'
import MonthEntry from '@/components/common/calendar/MonthEntry.vue'
import MonthGrid from '@/components/common/calendar/MonthGrid.vue'
import MonthSwitcher from '@/components/common/calendar/MonthSwitcher.vue'
import type { WorkOrder } from '@/types/equipment'
import { monthLabel, toIsoDate, type MonthCell } from '@/utils/calendarLayout'
import { formatDay } from '@/utils/equipmentDue'

/**
 * Monatsplan der Werkstatt nach dem Termin der Aufträge, mit demselben Kalender wie die Übungsplanung.
 * Termin und Frist sind getrennt: Ein Termin nach der Frist ist erlaubt, wird aber angezeigt.
 */
const props = defineProps<{ orders: WorkOrder[]; stationNames: Record<number, string> }>()
const emit = defineEmits<{ open: [order: WorkOrder]; reschedule: [order: WorkOrder, date: string | null] }>()

const now = new Date()
const todayIso = toIsoDate(now)
const year = ref(now.getFullYear())
const month = ref(now.getMonth())
const dragging = ref<WorkOrder | null>(null)

const sourceIcon: Record<WorkOrder['source'], string> = {
  due: 'pi pi-check-square',
  return: 'pi pi-inbox',
  defect: 'pi pi-wrench',
  manual: 'pi pi-file',
  missing: 'pi pi-search',
  recall: 'pi pi-megaphone',
}

const code = (o: WorkOrder) => [o.asset.group, o.asset.number].filter(Boolean).join('-')
/** Termin verstrichen, Frist verstrichen oder Termin erst nach der Frist */
function isLate(o: WorkOrder): boolean {
  if (o.due_date && o.due_date < todayIso) return true
  if (!o.planned_for) return false
  return o.planned_for < todayIso || (!!o.due_date && o.planned_for > o.due_date)
}
function meta(o: WorkOrder): string {
  const parts = [o.title || props.stationNames[o.station] || '']
  if (o.due_date) parts.push(`Frist ${formatDay(o.due_date)}`)
  if (o.due_date && o.planned_for && o.planned_for > o.due_date) parts.push('Termin nach der Frist')
  return parts.filter(Boolean).join(' · ')
}

const byDay = computed(() => {
  const map: Record<string, WorkOrder[]> = {}
  for (const o of props.orders) if (o.planned_for) (map[o.planned_for] ??= []).push(o)
  return map
})
const lists = computed(() =>
  [
    { key: 'overdue', title: 'Termin verstrichen', icon: 'pi pi-exclamation-circle', orders: props.orders.filter((o) => o.planned_for && o.planned_for < todayIso) },
    { key: 'unplanned', title: 'Ohne Termin', icon: 'pi pi-calendar-plus', orders: props.orders.filter((o) => !o.planned_for) },
  ].filter((list) => list.orders.length)
)

const day = ref<MonthCell | null>(null)
const dayOpen = ref(false)
const dayOrders = computed(() => (day.value ? byDay.value[day.value.iso] ?? [] : []))
const dayTitle = computed(() => day.value?.date.toLocaleDateString('de-DE', { weekday: 'long', day: 'numeric', month: 'long' }) ?? '')
function openDay(cell: MonthCell) {
  day.value = cell
  dayOpen.value = true
}
function openFromDay(order: WorkOrder) {
  dayOpen.value = false
  emit('open', order)
}

function reschedule(order: WorkOrder, event: Event) {
  emit('reschedule', order, (event.target as HTMLInputElement).value || null)
}
function drop(iso: string) {
  const order = dragging.value
  dragging.value = null
  if (!order || order.planned_for === iso) return
  emit('reschedule', order, iso)
}
</script>

<style scoped>
.cal { container: month-calendar / inline-size; display: flex; flex-direction: column; gap: var(--jf-space-1-5); min-width: 0; }
.cal__bar { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--jf-space-1); }
.cal__hint { font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
.cal__lists { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(18rem, 100%), 1fr)); align-items: start; gap: var(--jf-space-1); }
.cal__list { padding: 0 var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); background: var(--jf-color-card); }
.cal__list--overdue { border-color: var(--jf-color-danger); }
.cal__list summary { min-height: 2.75rem; line-height: 2.75rem; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); cursor: pointer; }
.cal__list summary:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.cal__list--overdue summary i { color: var(--jf-color-danger); }
.cal__list .orders { max-height: 18rem; overflow-y: auto; padding-bottom: var(--jf-space-1); }
.orders { list-style: none; margin: 0; padding: 0; display: grid; gap: var(--jf-space-0-5); }
.order { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--jf-space-1); padding: var(--jf-space-1); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-sm); }
.order__main { flex: 1 1 12rem; display: grid; gap: 2px; min-width: 0; min-height: 2.75rem; padding: 0; border: 0; background: none; color: var(--jf-color-text); font: inherit; text-align: left; cursor: pointer; }
.order__main:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.order__title { font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.order__meta { font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
.order__date { min-height: 2.75rem; padding: 0 var(--jf-space-1); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-sm); background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); }
.mono { font-family: ui-monospace, Consolas, monospace; font-weight: normal; color: var(--jf-color-text-muted); font-size: var(--jf-text-xs); }
</style>
