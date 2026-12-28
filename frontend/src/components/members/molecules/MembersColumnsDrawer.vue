<template>
  <AppDrawer
    :visible="visible"
    :position="isMobile ? 'bottom' : 'right'"
    header="Spalten"
    role="dialog"
    aria-label="Spalten"
    class="columns-drawer"
    @update:visible="emit('update:visible', $event)"
  >
    <div class="columns-drawer__body">
      <section aria-labelledby="columns-shown">
        <h2 id="columns-shown">Eingeblendet</h2>
        <p class="columns-drawer__hint">
          {{ isMobile ? 'Weicht deine Auswahl vom Standard ab, stehen diese Angaben zusätzlich auf der Karte. ' : '' }}Zum Sortieren am Griff ziehen. Filter richten sich nach den eingeblendeten Spalten.
        </p>
        <ul class="columns-drawer__list">
          <li class="columns-drawer__row columns-drawer__row--fixed">
            <i class="pi pi-lock" aria-hidden="true"></i>
            <span class="columns-drawer__label">Name</span>
            <small>immer sichtbar</small>
          </li>
          <li
            v-for="(column, index) in shown"
            :key="column.key"
            :ref="(element) => setRow(element as HTMLElement | null, index)"
            class="columns-drawer__row"
            :class="{ 'columns-drawer__row--dragging': dragging === index }"
          >
            <span class="columns-drawer__handle" aria-hidden="true" @pointerdown="start($event, index)"><i class="pi pi-bars"></i></span>
            <span class="columns-drawer__label">{{ column.label }}</span>
            <Button icon="pi pi-arrow-up" text severity="secondary" :aria-label="`${column.label} nach vorn`" :disabled="index === 0" @click="move(index, index - 1)" />
            <Button icon="pi pi-arrow-down" text severity="secondary" :aria-label="`${column.label} nach hinten`" :disabled="index === shown.length - 1" @click="move(index, index + 1)" />
            <Button icon="pi pi-times" text severity="secondary" :aria-label="`${column.label} ausblenden`" @click="hide(column.key)" />
          </li>
        </ul>
        <p class="sr-only" role="status">{{ announcement }}</p>
      </section>

      <button v-if="canEditCards" type="button" class="columns-drawer__cards" @click="emit('edit-cards')">
        <i class="pi pi-mobile" aria-hidden="true"></i>
        <span><strong>Handykarten einstellen</strong><small>Welche Angaben alle am Handy unter dem Namen sehen</small></span>
        <i class="pi pi-chevron-right" aria-hidden="true"></i>
      </button>

      <section aria-labelledby="columns-more">
        <h2 id="columns-more">Weitere Spalten</h2>
        <IconField>
          <InputIcon class="pi pi-search" />
          <InputText v-model="search" placeholder="Spalte suchen …" aria-label="Spalte suchen" fluid />
        </IconField>
        <div v-for="group in hiddenGroups" :key="group.label" class="columns-drawer__group">
          <h3>{{ group.label }}</h3>
          <button v-for="column in group.columns" :key="column.key" type="button" class="columns-drawer__add" :aria-label="`${column.label} einblenden`" @click="show(column)">
            <i class="pi pi-plus" aria-hidden="true"></i>{{ column.label }}
          </button>
        </div>
        <p v-if="!hiddenGroups.length" class="columns-drawer__hint">{{ search ? 'Keine passende Spalte.' : 'Alle Spalten sind eingeblendet.' }}</p>
      </section>
    </div>
    <template #footer>
      <div class="columns-drawer__footer">
        <Button label="Standard" icon="pi pi-undo" severity="secondary" text @click="emit('reset')" />
        <Button label="Fertig" @click="emit('update:visible', false)" />
      </div>
    </template>
  </AppDrawer>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import Button from 'primevue/button'
import AppDrawer from '@/components/common/AppDrawer.vue'
import IconField from 'primevue/iconfield'
import InputIcon from 'primevue/inputicon'
import InputText from 'primevue/inputtext'
import { useMobile } from '@/composables/useMobile'
import { usePointerReorder } from '@/composables/usePointerReorder'
import type { MemberColumn } from '@/types/memberTable'
import { moveKey } from '@/utils/memberColumns'

/** Choose and order the table's columns; every change applies at once. */
const props = defineProps<{ visible: boolean; columns: MemberColumn[]; shown: MemberColumn[]; canEditCards?: boolean }>()
const emit = defineEmits<{ 'update:visible': [value: boolean]; change: [keys: string[]]; reset: []; 'edit-cards': [] }>()

const { isMobile } = useMobile()
const search = ref('')
const announcement = ref('')
const rows = ref<HTMLElement[]>([])
const { dragging, start } = usePointerReorder(() => rows.value.slice(0, props.shown.length), move)

const keys = computed(() => props.shown.map((column) => column.key))
const hiddenGroups = computed(() => {
  const term = search.value.trim().toLowerCase()
  const groups = new Map<string, MemberColumn[]>()
  for (const column of props.columns) {
    if (keys.value.includes(column.key) || !column.label.toLowerCase().includes(term)) continue
    groups.set(column.group, [...(groups.get(column.group) ?? []), column])
  }
  return [...groups].map(([label, columns]) => ({ label, columns }))
})

function setRow(element: HTMLElement | null, index: number) {
  if (element) rows.value[index] = element
}

function move(from: number, to: number) {
  const column = props.shown[from]
  emit('change', moveKey(keys.value, from, to))
  if (column) announcement.value = `${column.label} steht jetzt an Stelle ${to + 1} von ${props.shown.length}`
}

function show(column: MemberColumn) {
  emit('change', [...keys.value, column.key])
  announcement.value = `${column.label} eingeblendet`
}

function hide(key: string) {
  emit('change', keys.value.filter((entry) => entry !== key))
}
</script>

<style scoped>
.columns-drawer__body {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-3);
}

h2 {
  margin: 0 0 var(--jf-space-0-5);
  font-size: var(--jf-text-md);
}

h3 {
  margin: var(--jf-space-2) 0 var(--jf-space-1);
  color: var(--jf-color-text-muted);
  font-size: var(--jf-text-sm);
  font-weight: var(--jf-weight-semibold);
}

.columns-drawer__hint {
  margin: 0 0 var(--jf-space-1);
  color: var(--jf-color-text-muted);
  font-size: var(--jf-text-sm);
}

.columns-drawer__list {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-0-5);
  margin: 0;
  padding: 0;
  list-style: none;
}

.columns-drawer__row {
  display: flex;
  align-items: center;
  min-height: 3rem;
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-md);
  background: var(--jf-color-card);
}

.columns-drawer__row :deep(.p-button) {
  width: var(--jf-touch-target);
  height: var(--jf-touch-target);
}

.columns-drawer__row--fixed {
  gap: var(--jf-space-1);
  padding: 0 var(--jf-space-1-5);
  background: var(--jf-color-ground);
  color: var(--jf-color-text-muted);
}

.columns-drawer__row--dragging {
  border-color: var(--jf-color-primary);
  box-shadow: var(--jf-shadow-lg);
  position: relative;
  z-index: 1;
}

.columns-drawer__handle {
  display: grid;
  place-items: center;
  flex: none;
  width: var(--jf-touch-target);
  height: var(--jf-touch-target);
  color: var(--jf-color-text-muted);
  cursor: grab;
  touch-action: none;
  user-select: none;
  -webkit-user-select: none;
}

.columns-drawer__row--dragging .columns-drawer__handle {
  cursor: grabbing;
}

.columns-drawer__label {
  flex: 1;
  min-width: 0;
  overflow-wrap: anywhere;
}

.columns-drawer__add {
  display: inline-flex;
  align-items: center;
  gap: var(--jf-space-0-5);
  min-height: var(--jf-touch-target);
  margin: 0 var(--jf-space-0-5) var(--jf-space-0-5) 0;
  padding: 0 var(--jf-space-1-5);
  border: 1px dashed var(--jf-color-border);
  border-radius: var(--jf-radius-md);
  background: transparent;
  color: var(--jf-color-text);
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.columns-drawer__add:hover {
  border-style: solid;
  background: var(--surface-hover);
}

.columns-drawer__add:focus-visible {
  outline: var(--jf-focus-ring);
  outline-offset: 1px;
}

.columns-drawer__add i {
  color: var(--jf-color-primary);
  font-size: 0.75rem;
}

.columns-drawer__cards {
  display: flex;
  align-items: center;
  gap: var(--jf-space-1-5);
  min-height: 3.5rem;
  padding: var(--jf-space-1) var(--jf-space-1-5);
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-md);
  background: var(--jf-color-card);
  color: var(--jf-color-text);
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.columns-drawer__cards:hover {
  background: var(--surface-hover);
}

.columns-drawer__cards:focus-visible {
  outline: var(--jf-focus-ring);
  outline-offset: 1px;
}

.columns-drawer__cards span {
  display: flex;
  flex: 1;
  flex-direction: column;
}

.columns-drawer__cards small {
  color: var(--jf-color-text-muted);
}

.columns-drawer__footer {
  display: flex;
  justify-content: space-between;
}

.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
</style>

<style>
.p-drawer-mask .columns-drawer.p-drawer { width: min(28rem, 100vw); }
.p-drawer-mask.p-drawer-bottom .columns-drawer.p-drawer { width: 100vw; height: 85vh; border-radius: var(--jf-radius-lg) var(--jf-radius-lg) 0 0; }
</style>
