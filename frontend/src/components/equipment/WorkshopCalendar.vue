<template>
  <section class="cal" aria-label="Werkstattkalender">
    <div class="cal__bar">
      <Button icon="pi pi-chevron-left" text rounded severity="secondary" aria-label="Vorherige Woche" @click="shift(-7)" />
      <strong class="cal__range">{{ rangeLabel }}</strong>
      <Button icon="pi pi-chevron-right" text rounded severity="secondary" aria-label="Nächste Woche" @click="shift(7)" />
      <Button label="Heute" size="small" text @click="start = monday(new Date())" />
      <span class="cal__hint">Termin ändern: Auftrag auf einen Tag ziehen oder Datum am Auftrag wählen.</span>
    </div>

    <div class="cal__grid">
      <div
        v-for="day in days"
        :key="day.iso"
        class="day"
        :class="{ 'day--today': day.iso === todayIso, 'day--over': dragOver === day.iso, 'day--weekend': day.weekend }"
        @dragover.prevent="dragOver = day.iso"
        @dragleave="dragOver = ''"
        @drop.prevent="drop(day.iso)"
      >
        <h3 class="day__head">{{ day.label }}<span class="day__count">{{ byDay[day.iso]?.length || '' }}</span></h3>
        <ul class="day__orders">
          <li v-for="o in byDay[day.iso] ?? []" :key="o.id" class="order" draggable="true" @dragstart="dragging = o">
            <button type="button" class="order__main" @click="emit('open', o)">
              <span class="order__title">{{ o.asset.name }} <span class="mono">{{ [o.asset.group, o.asset.number].filter(Boolean).join('-') }}</span></span>
              <span class="order__meta">{{ o.title || stationNames[o.station] }}</span>
            </button>
            <input type="date" class="order__date" :value="o.planned_for ?? ''" :aria-label="`Termin für ${o.asset.name}`" @change="reschedule(o, ($event.target as HTMLInputElement).value)" />
          </li>
        </ul>
      </div>
    </div>

    <div v-if="overdue.length || unplanned.length" class="cal__lists">
      <div v-if="overdue.length" class="cal__list">
        <h3>Überfällig ({{ overdue.length }})</h3>
        <ul class="day__orders">
          <li v-for="o in overdue" :key="o.id" class="order order--late" draggable="true" @dragstart="dragging = o">
            <button type="button" class="order__main" @click="emit('open', o)"><span class="order__title">{{ o.asset.name }}</span><span class="order__meta">geplant {{ fmt(o.planned_for) }} · {{ o.title || stationNames[o.station] }}</span></button>
          </li>
        </ul>
      </div>
      <div v-if="unplanned.length" class="cal__list">
        <h3>Ohne Termin ({{ unplanned.length }})</h3>
        <ul class="day__orders">
          <li v-for="o in unplanned" :key="o.id" class="order" draggable="true" @dragstart="dragging = o">
            <button type="button" class="order__main" @click="emit('open', o)"><span class="order__title">{{ o.asset.name }}</span><span class="order__meta">{{ o.title || stationNames[o.station] }}</span></button>
            <input type="date" class="order__date" :aria-label="`Termin für ${o.asset.name}`" @change="reschedule(o, ($event.target as HTMLInputElement).value)" />
          </li>
        </ul>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import Button from 'primevue/button'
import { useToast } from 'primevue/usetoast'
import { equipmentApi } from '@/api/equipment'
import type { WorkOrder } from '@/types/equipment'
import { getApiErrorMessage } from '@/utils/apiError'

/**
 * Wochenplan der Werkstatt aus dem Plandatum der Aufträge (fällige Prüfungen kommen mit ihrem Fälligkeitstag).
 * Umplanen per Ziehen oder Datumsfeld; erledigte Aufträge erscheinen nicht.
 */
const props = defineProps<{ orders: WorkOrder[]; stationNames: Record<number, string> }>()
const emit = defineEmits<{ open: [order: WorkOrder]; changed: [] }>()
const toast = useToast()

const iso = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
function monday(d: Date) {
  const x = new Date(d.getFullYear(), d.getMonth(), d.getDate())
  x.setDate(x.getDate() - ((x.getDay() + 6) % 7))
  return x
}
const todayIso = iso(new Date())
const start = ref(monday(new Date()))
const dragging = ref<WorkOrder | null>(null)
const dragOver = ref('')

const days = computed(() =>
  Array.from({ length: 7 }, (_, i) => {
    const d = new Date(start.value)
    d.setDate(d.getDate() + i)
    return { iso: iso(d), label: d.toLocaleDateString('de-DE', { weekday: 'short', day: '2-digit', month: '2-digit' }), weekend: i >= 5 }
  })
)
const rangeLabel = computed(() => `${days.value[0]!.label} – ${days.value[6]!.label}`)
const byDay = computed(() => {
  const map: Record<string, WorkOrder[]> = {}
  for (const o of props.orders) if (o.planned_for) (map[o.planned_for] ??= []).push(o)
  return map
})
const overdue = computed(() => props.orders.filter((o) => o.planned_for && o.planned_for < todayIso))
const unplanned = computed(() => props.orders.filter((o) => !o.planned_for))

const fmt = (value: string | null) => (value ? new Date(`${value}T00:00`).toLocaleDateString('de-DE') : '')
function shift(daysBy: number) {
  const d = new Date(start.value)
  d.setDate(d.getDate() + daysBy)
  start.value = d
}

async function reschedule(order: WorkOrder, date: string) {
  try {
    await equipmentApi.updateOrder(order.id, { planned_for: date || null })
    toast.add({ severity: 'success', summary: date ? `${order.asset.name}: ${fmt(date)}` : 'Termin entfernt', life: 2000 })
    emit('changed')
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht umgeplant', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 4000 })
  }
}
function drop(day: string) {
  dragOver.value = ''
  const order = dragging.value
  dragging.value = null
  if (order && order.planned_for !== day) void reschedule(order, day)
}
</script>

<style scoped>
.cal { display: grid; gap: var(--jf-space-1-5); }
.cal__bar { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1); }
.cal__range { font-size: var(--jf-text-base); }
.cal__hint { margin-left: auto; font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
.cal__grid { display: grid; grid-template-columns: repeat(7, minmax(9rem, 1fr)); gap: var(--jf-space-1); overflow-x: auto; }
@media (max-width: 800px) { .cal__grid { grid-template-columns: minmax(0, 1fr); } }
.day { display: grid; align-content: start; gap: var(--jf-space-0-5); min-height: 8rem; padding: var(--jf-space-1); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); background: var(--jf-color-card); }
.day--weekend { background: var(--jf-color-ground); }
.day--today { border-color: var(--jf-color-primary); }
.day--over { outline: 2px dashed var(--jf-color-primary); }
.day__head { display: flex; justify-content: space-between; margin: 0; font-size: var(--jf-text-sm); }
.day__count { color: var(--jf-color-text-muted); font-weight: normal; }
.day__orders { list-style: none; margin: 0; padding: 0; display: grid; gap: var(--jf-space-0-5); }
.order { display: grid; gap: 2px; padding: 6px; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-sm); background: var(--jf-color-card); cursor: grab; }
.order--late { border-color: var(--jf-color-danger); }
.order__main { display: grid; gap: 2px; padding: 0; border: 0; background: none; color: var(--jf-color-text); font: inherit; text-align: left; cursor: pointer; }
.order__main:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.order__title { font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.order__meta { font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
.order__date { font: inherit; font-size: var(--jf-text-xs); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-sm); background: var(--jf-color-card); color: var(--jf-color-text); padding: 2px 4px; }
.mono { font-family: ui-monospace, Consolas, monospace; font-weight: normal; color: var(--jf-color-text-muted); font-size: var(--jf-text-xs); }
.cal__lists { display: grid; grid-template-columns: repeat(auto-fit, minmax(16rem, 1fr)); gap: var(--jf-space-1-5); }
.cal__list h3 { margin: 0 0 var(--jf-space-0-5); font-size: var(--jf-text-sm); }
</style>
