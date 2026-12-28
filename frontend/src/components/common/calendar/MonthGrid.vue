<template>
  <div ref="gridEl" class="cal-grid" :style="{ '--cal-weeks': String(cells.length / 7) }" :aria-label="label" role="group">
    <div v-for="(name, index) in WEEK_DAYS" :key="name" class="cal-weekday" :class="{ 'is-weekend': index >= 5 }">
      <abbr :title="name">{{ name.slice(0, 2) }}</abbr>
    </div>

    <div
      v-for="cell in cells"
      :key="cell.iso"
      class="cal-cell"
      :class="{
        'other-month': !cell.inMonth,
        'today': cell.isToday,
        'is-weekend': cell.isWeekend,
        'is-dense': isDense(cell),
        'is-drop-target': dropTarget === cell.iso,
      }"
      @click="cell.inMonth && emit('open-day', cell)"
      @dragover="onDragOver($event, cell)"
      @dragleave="dropTarget = ''"
      @drop="onDrop($event, cell)"
    >
      <button
        v-if="cell.inMonth"
        type="button"
        class="cell-day"
        :aria-label="dayLabel(cell)"
        :aria-current="cell.isToday ? 'date' : undefined"
        @click.stop="emit('open-day', cell)"
      >{{ cell.day }}</button>
      <span v-else class="cell-day" aria-hidden="true">{{ cell.day }}</span>
      <div class="cell-sessions">
        <template v-for="entry in entriesOf(cell).slice(0, shownCount(cell))" :key="entryKey(entry)">
          <slot name="entry" :entry="entry" />
        </template>
        <button
          v-if="hiddenCount(cell)"
          type="button"
          class="more-pill"
          :aria-label="`${hiddenCount(cell)} weitere ${noun[1]} am ${dayLabel(cell)}`"
          @click.stop="emit('open-day', cell)"
        >
          +{{ hiddenCount(cell) }} weitere
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts" generic="T">
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import {
  DEFAULT_SESSIONS_PER_CELL,
  monthCells,
  sessionCapacity,
  visibleSessionCount,
  type MonthCell,
} from '@/utils/calendarLayout'

/**
 * Month grid shared by the training calendar and the workshop calendar. The host lists the
 * entries per day and renders one entry through the `entry` slot (see MonthEntry.vue); it needs
 * `container: month-calendar / inline-size` for the responsive sizes.
 */
const props = defineProps<{
  year: number
  /** 0-based */
  month: number
  entries: Record<string, T[]>
  entryKey: (entry: T) => string | number
  label: string
  /** Singular and plural for the day labels, e.g. ['Übung', 'Übungen'] */
  noun: [string, string]
  /** Spoken when a day has no entries, e.g. 'keine Übung' */
  emptyLabel: string
  /** Entries can be dropped on a day */
  droppable?: boolean
}>()
const emit = defineEmits<{ 'open-day': [cell: MonthCell]; 'drop-day': [iso: string] }>()

const WEEK_DAYS = ['Montag', 'Dienstag', 'Mittwoch', 'Donnerstag', 'Freitag', 'Samstag', 'Sonntag']
const cells = computed(() => monthCells(props.year, props.month))
const entriesOf = (cell: MonthCell): T[] => props.entries[cell.iso] ?? []

function dayLabel(cell: MonthCell): string {
  const date = cell.date.toLocaleDateString('de-DE', { weekday: 'long', day: 'numeric', month: 'long' })
  const count = entriesOf(cell).length
  const text = count === 0 ? props.emptyLabel : `${count} ${props.noun[count === 1 ? 0 : 1]}`
  return `${date}${cell.isToday ? ' (heute)' : ''}, ${text}`
}

const dropTarget = ref('')
function onDragOver(event: DragEvent, cell: MonthCell) {
  if (!props.droppable) return
  event.preventDefault()
  dropTarget.value = cell.iso
}
function onDrop(event: DragEvent, cell: MonthCell) {
  if (!props.droppable) return
  event.preventDefault()
  dropTarget.value = ''
  emit('drop-day', cell.iso)
}

// UX-09: on desktops the month fills the screen height; each day then lists as many
// entries as fit before "+N weitere". Large cells show detailed entries (two-line
// title, location); a day with more entries than fit that way switches to one-line
// entries. Without a fixed cell height (phones, tests) the previous three entries remain.
const gridEl = ref<HTMLElement | null>(null)
const capacity = ref<{ detailed: number; compact: number } | null>(null)
let resizeObserver: ResizeObserver | null = null
let measureFrame = 0

function isDense(cell: MonthCell): boolean {
  return !!capacity.value && entriesOf(cell).length > capacity.value.detailed
}

function shownCount(cell: MonthCell): number {
  if (!capacity.value) return DEFAULT_SESSIONS_PER_CELL
  return visibleSessionCount(entriesOf(cell).length, isDense(cell) ? capacity.value.compact : capacity.value.detailed)
}

const hiddenCount = (cell: MonthCell) => Math.max(0, entriesOf(cell).length - shownCount(cell))

function cssLengthPx(element: HTMLElement, property: string, fallbackRem: number): number {
  const remPx = parseFloat(getComputedStyle(document.documentElement).fontSize) || 16
  const value = parseFloat(getComputedStyle(element).getPropertyValue(property))
  return (Number.isFinite(value) ? value : fallbackRem) * remPx
}

function measureCells() {
  const grid = gridEl.value
  // The stylesheet marks the fill-height layout; elsewhere rows grow with their content.
  if (!grid || getComputedStyle(grid).getPropertyValue('--cal-fill').trim() !== '1') {
    capacity.value = null
    return
  }
  // The smallest cell decides: a busy week may have grown beyond its share.
  let available = Infinity
  let gap = 2
  for (const cell of grid.querySelectorAll<HTMLElement>('.cal-cell')) {
    const list = cell.querySelector<HTMLElement>('.cell-sessions')
    if (!list) continue
    gap = parseFloat(getComputedStyle(list).rowGap) || gap
    available = Math.min(available, cell.getBoundingClientRect().bottom - list.getBoundingClientRect().top - parseFloat(getComputedStyle(cell).paddingBottom))
  }
  if (!Number.isFinite(available)) return
  // Entry heights are fixed in the stylesheet (rem), so the count never depends on titles.
  // Never fewer than before UX-09: the week grows instead.
  capacity.value = {
    detailed: sessionCapacity(available, cssLengthPx(grid, '--cal-entry-detailed', 1.75), gap),
    compact: Math.max(DEFAULT_SESSIONS_PER_CELL + 1, sessionCapacity(available, cssLengthPx(grid, '--cal-entry-compact', 1.75), gap)),
  }
}

function scheduleMeasure() {
  cancelAnimationFrame(measureFrame)
  measureFrame = requestAnimationFrame(measureCells)
}

watch(gridEl, (grid, previous) => {
  if (typeof ResizeObserver === 'undefined') return
  resizeObserver ??= new ResizeObserver(scheduleMeasure)
  if (previous) resizeObserver.unobserve(previous)
  if (grid) resizeObserver.observe(grid)
}, { flush: 'post' })
watch([cells, () => props.entries], () => { void nextTick(scheduleMeasure) })
onBeforeUnmount(() => {
  resizeObserver?.disconnect()
  cancelAnimationFrame(measureFrame)
})
</script>

<style scoped>
/* Month grid */
.cal-grid {
  --cal-cell-min-height: clamp(5.5rem, 11.5vh, 10rem);
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  grid-template-rows: auto;
  grid-auto-rows: minmax(var(--cal-cell-min-height), auto);
  gap: 1px;
  background: var(--jf-color-border);
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-lg);
  box-shadow: var(--jf-shadow-sm);
  overflow: hidden;
}

.cal-weekday {
  padding: var(--jf-space-1) var(--jf-space-1);
  background: var(--jf-color-card);
  color: var(--jf-color-text-muted);
  font-size: var(--jf-text-xs);
  font-weight: var(--jf-weight-semibold);
  letter-spacing: 0.06em;
  text-transform: uppercase;
  text-align: left;
}

.cal-weekday abbr {
  text-decoration: none;
}

.cal-cell {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-0-5);
  min-width: 0;
  padding: var(--jf-space-0-5);
  background: var(--jf-color-card);
  cursor: pointer;
  transition: background-color var(--jf-duration);
}

.cal-cell.is-weekend,
.cal-weekday.is-weekend {
  background: color-mix(in srgb, var(--jf-color-ground) 55%, var(--jf-color-card));
}

.cal-cell:not(.other-month):hover {
  background: var(--surface-hover);
}

.cal-cell.other-month {
  background: var(--jf-color-ground);
  cursor: default;
}

.cell-day {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  align-self: flex-start;
  flex-shrink: 0;
  min-width: 1.75rem;
  height: 1.75rem;
  padding: 0 var(--jf-space-0-5);
  border: 0;
  border-radius: 999px;
  background: transparent;
  color: var(--jf-color-text);
  font: inherit;
  font-size: var(--jf-text-sm);
  font-weight: var(--jf-weight-semibold);
  font-variant-numeric: tabular-nums;
  line-height: 1;
}

button.cell-day {
  cursor: pointer;
}

button.cell-day:hover {
  background: var(--jf-color-selected);
  color: var(--jf-color-selected-text);
}

.other-month .cell-day {
  color: var(--jf-color-text-muted);
  font-weight: var(--jf-weight-medium);
}

/* Today: filled day number plus a thin inset ring, not colour alone */
.cal-cell.today {
  box-shadow: inset 0 0 0 2px var(--jf-color-primary);
}

.cal-cell.today .cell-day,
.cal-cell.today button.cell-day:hover {
  background: var(--jf-color-primary);
  color: var(--jf-color-on-primary);
}

.cell-sessions {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.cal-cell.is-drop-target {
  outline: 2px dashed var(--jf-color-primary);
  outline-offset: -2px;
}

.more-pill {
  align-self: flex-start;
  min-height: 1.5rem;
  padding: 0 var(--jf-space-0-5);
  border: 0;
  border-radius: var(--jf-radius-sm);
  background: transparent;
  color: var(--jf-color-text-muted);
  font: inherit;
  font-size: var(--jf-text-xs);
  font-weight: var(--jf-weight-semibold);
  cursor: pointer;
}

.more-pill:hover {
  color: var(--jf-color-text);
  background: var(--surface-hover);
}

.cell-day:focus-visible,
.more-pill:focus-visible {
  outline: var(--jf-focus-ring);
  outline-offset: 1px;
}

@media (pointer: coarse) {
  .more-pill { min-height: 2rem; }
}

/* Large screens: more room per day */
@container month-calendar (min-width: 75rem) {
  .cal-cell { padding: var(--jf-space-1); }
  .cal-weekday { padding: var(--jf-space-1) var(--jf-space-1-5); }
}

/*
 * UX-09: desktops fill the remaining screen height; the weeks share it equally
 * (minimum row height as on notebooks, so short screens scroll as before).
 * --cal-fill tells the script that cells have a fixed height to fill with entries;
 * --cal-entry-* are the largest entry heights it plans with.
 */
@media (min-width: 1024px) {
  .cal-grid {
    --cal-fill: 1;
    --cal-entry-compact: 1.5rem;
    --cal-entry-detailed: var(--cal-entry-compact);
    flex: 1 1 0;
    /* Weekday row plus the minimum week rows; below that the page scrolls. */
    min-height: calc(2.5rem + var(--cal-weeks, 6) * var(--cal-cell-min-height));
    grid-template-rows: auto;
    /* A busy week may still grow (at least three entries per day, as on notebooks before). */
    grid-auto-rows: minmax(auto, 1fr);
  }
}

@media (min-width: 1024px) and (pointer: coarse) {
  .cal-grid { --cal-entry-compact: 2rem; }
}

@container month-calendar (min-width: 75rem) {
  .cal-grid { --cal-entry-compact: 1.75rem; }
}

/* Large screens (about 1600 px of calendar and more): roomier cells */
@container month-calendar (min-width: 100rem) {
  .cal-grid { --cal-entry-detailed: 4rem; }
  .cal-cell { padding: var(--jf-space-1) var(--jf-space-1-5); gap: var(--jf-space-1); }
  .cell-sessions { gap: var(--jf-space-0-5); }
  .cell-day { min-width: 2rem; height: 2rem; font-size: var(--jf-text-md); }
  .cal-weekday { padding: var(--jf-space-1-5); font-size: var(--jf-text-sm); }
}

/* Phones: compact cells */
@container month-calendar (max-width: 34rem) {
  .cal-grid { --cal-cell-min-height: 4rem; }
  .cal-cell { padding: 2px; gap: 2px; }
  .cal-weekday { padding: var(--jf-space-0-5) 2px; text-align: center; letter-spacing: 0; }
  .cell-day { min-width: 1.5rem; height: 1.5rem; font-size: var(--jf-text-xs); }
  .more-pill { font-size: 0.65rem; padding: 0 2px; }
}
</style>
