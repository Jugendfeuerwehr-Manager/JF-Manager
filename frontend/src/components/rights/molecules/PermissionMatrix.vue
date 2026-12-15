<template>
  <div class="permission-matrix">
    <div class="matrix-tools">
      <label class="visually-hidden" :for="`${idPrefix}-search`">Rechte suchen</label>
      <InputText :id="`${idPrefix}-search`" v-model="search" type="search" placeholder="Rechte suchen …" class="search" />
      <Button
        :label="onlyActive ? 'Alle zeigen' : 'Nur gesetzte'"
        severity="secondary"
        outlined
        :aria-pressed="onlyActive"
        @click="onlyActive = !onlyActive"
      />
      <Button
        v-if="hasTechnical"
        :label="showTechnical ? 'Systeminterne ausblenden' : 'Systeminterne zeigen'"
        severity="secondary"
        text
        :aria-pressed="showTechnical"
        @click="showTechnical = !showTechnical"
      />
    </div>

    <p v-if="!visibleAreas.length" class="empty">Keine passenden Rechte.</p>

    <section v-for="area in visibleAreas" :key="area.key" class="area">
      <button
        type="button"
        class="area-head"
        :aria-expanded="isOpen(area.key)"
        :aria-controls="`${idPrefix}-${area.key}`"
        @click="toggleArea(area.key)"
      >
        <i class="pi" :class="isOpen(area.key) ? 'pi-chevron-down' : 'pi-chevron-right'" aria-hidden="true" />
        <span class="area-name">{{ area.label }}</span>
        <span class="badge" :class="{ active: area.selected > 0 }">{{ area.selected }} von {{ area.total }}</span>
      </button>

      <div v-if="isOpen(area.key)" :id="`${idPrefix}-${area.key}`" class="area-body">
        <p v-if="area.technical" class="hint">Systeminterne Rechte werden normalerweise nicht vergeben.</p>
        <div v-if="!readonly" class="quick">
          <Button label="Alles ansehen" size="small" severity="secondary" outlined @click="setMany(area.viewNames, true)" />
          <Button label="Alles setzen" size="small" severity="secondary" outlined @click="setMany(area.names, true)" />
          <Button label="Nichts setzen" size="small" severity="secondary" outlined @click="setMany(area.names, false)" />
        </div>
        <div class="grid-scroll">
          <div class="rights-grid" role="table" :aria-label="`Rechte im Bereich ${area.label}`">
            <div class="row head" role="row">
              <span role="columnheader">Objekt</span>
              <span v-for="action in ACTIONS" :key="action.key" role="columnheader" class="center">{{ action.label }}</span>
              <span role="columnheader">Weitere</span>
              <span role="columnheader" class="center">Alle</span>
            </div>
            <div
              v-for="object in area.objects"
              :key="object.key"
              class="row"
              :class="{ focused: focusObject === object.key }"
              role="row"
            >
              <span role="cell">
                <button type="button" class="object" @click="emit('focus', object.rights[0]!.name)">
                  <span class="object-name">
                    {{ object.label }}
                    <span v-if="object.sensitive" class="sensitive-tag">sensibel</span>
                  </span>
                  <span class="object-what">{{ object.what }}</span>
                </button>
              </span>
              <span v-for="action in ACTIONS" :key="action.key" role="cell" class="center">
                <button
                  v-if="object.byAction[action.key]"
                  type="button"
                  class="box"
                  :class="boxClass(object.byAction[action.key]!.name)"
                  :aria-pressed="isOn(object.byAction[action.key]!.name)"
                  :aria-label="`${object.label} – ${action.label}`"
                  :disabled="readonly"
                  @click="flip(object.byAction[action.key]!.name)"
                  @focus="emit('focus', object.byAction[action.key]!.name)"
                >
                  <i v-if="isOn(object.byAction[action.key]!.name)" class="pi pi-check" aria-hidden="true" />
                </button>
                <span v-else class="none" aria-hidden="true">–</span>
              </span>
              <span role="cell" class="extras">
                <button
                  v-for="extra in object.extras"
                  :key="extra.name"
                  type="button"
                  class="pill"
                  :class="boxClass(extra.name)"
                  :aria-pressed="isOn(extra.name)"
                  :disabled="readonly"
                  @click="flip(extra.name)"
                  @focus="emit('focus', extra.name)"
                >
                  <i class="pi" :class="isOn(extra.name) ? 'pi-check' : 'pi-plus'" aria-hidden="true" />
                  {{ extra.label }}
                </button>
              </span>
              <span role="cell" class="center">
                <button
                  type="button"
                  class="box small"
                  :class="{ on: object.allOn }"
                  :aria-pressed="object.allOn"
                  :aria-label="`Alle Rechte für ${object.label}`"
                  :disabled="readonly"
                  @click="setMany(object.names, !object.allOn)"
                >
                  <i v-if="object.allOn" class="pi pi-check" aria-hidden="true" />
                </button>
              </span>
            </div>
          </div>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import type { CatalogArea, CatalogRight } from '@/types/permission-catalog'
import { toggleRight, type IndexedRight } from '@/utils/permissionMatrix'

interface Props {
  areas: CatalogArea[]
  index: Map<string, IndexedRight>
  selected: string[]
  /** Saved state; rights that differ get a change marker. */
  saved?: string[]
  focus?: string | null
  readonly?: boolean
  /** Rights that are set elsewhere (e.g. organisation scope) and stay hidden here. */
  hidden?: string[]
  idPrefix?: string
  initiallyOpen?: string[]
}

const props = withDefaults(defineProps<Props>(), {
  saved: () => [],
  focus: null,
  readonly: false,
  hidden: () => [],
  idPrefix: 'rights',
  initiallyOpen: () => [],
})
const emit = defineEmits<{ 'update:selected': [value: string[]]; focus: [name: string] }>()

const ACTIONS = [
  { key: 'view', label: 'Ansehen' },
  { key: 'add', label: 'Anlegen' },
  { key: 'change', label: 'Ändern' },
  { key: 'delete', label: 'Löschen' },
] as const

const search = ref('')
const onlyActive = ref(false)
const showTechnical = ref(false)
const open = ref<string[]>([...props.initiallyOpen])

const selectedSet = computed(() => new Set(props.selected))
const savedSet = computed(() => new Set(props.saved))
const hiddenSet = computed(() => new Set(props.hidden))
const hasTechnical = computed(() => props.areas.some(area => area.technical))
const focusObject = computed(() => (props.focus ? props.index.get(props.focus)?.object.key : null))

const isOn = (name: string) => selectedSet.value.has(name)
const isOpen = (key: string) => open.value.includes(key) || search.value.trim() !== ''

function boxClass(name: string) {
  return { on: isOn(name), changed: isOn(name) !== savedSet.value.has(name) }
}

function matches(right: CatalogRight, objectText: string, query: string) {
  if (!query) return true
  return `${objectText} ${right.label} ${right.allows} ${right.name}`.toLocaleLowerCase('de').includes(query)
}

const visibleAreas = computed(() => {
  const query = search.value.trim().toLocaleLowerCase('de')
  return props.areas
    .filter(area => !area.technical || showTechnical.value)
    .map(area => {
      const objects = area.objects
        .map(object => {
          const rights = object.rights.filter(right => !hiddenSet.value.has(right.name))
          const objectText = `${object.label} ${object.what}`
          const shown = rights.filter(right => matches(right, objectText, query))
          return { object, rights, shown }
        })
        .filter(({ rights, shown }) => shown.length && (!onlyActive.value || rights.some(right => isOn(right.name))))
        .map(({ object, rights }) => {
          const byAction: Partial<Record<string, CatalogRight>> = {}
          for (const right of rights) if (right.action !== 'extra') byAction[right.action] = right
          const names = rights.map(right => right.name)
          return {
            key: object.key,
            label: object.label,
            what: object.what,
            rights,
            names,
            byAction,
            extras: rights.filter(right => right.action === 'extra'),
            sensitive: rights.some(right => right.sensitive),
            allOn: names.length > 0 && names.every(isOn),
          }
        })
      const names = objects.flatMap(object => object.names)
      return {
        key: area.key,
        label: area.label,
        technical: area.technical,
        objects,
        names,
        viewNames: objects.map(object => object.byAction.view?.name).filter((name): name is string => Boolean(name)),
        total: names.length,
        selected: names.filter(isOn).length,
      }
    })
    .filter(area => area.objects.length)
})

function toggleArea(key: string) {
  open.value = open.value.includes(key) ? open.value.filter(entry => entry !== key) : [...open.value, key]
}

function flip(name: string) {
  if (props.readonly) return
  emit('focus', name)
  emit('update:selected', [...toggleRight(props.selected, name, !isOn(name), props.index)].sort())
}

function setMany(names: string[], on: boolean) {
  if (props.readonly) return
  let next: Set<string> = new Set(props.selected)
  for (const name of names) next = toggleRight(next, name, on, props.index)
  emit('update:selected', [...next].sort())
}
</script>

<style scoped>
.permission-matrix { display: flex; flex-direction: column; gap: var(--jf-space-1-5); min-width: 0; }
.matrix-tools { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); align-items: center; }
.search { flex: 1 1 14rem; min-height: var(--jf-touch-target); }
.visually-hidden { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
.empty, .hint { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.area { border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); overflow: hidden; background: var(--jf-color-card); }
.area-head {
  width: 100%; display: flex; align-items: center; gap: var(--jf-space-1); min-height: var(--jf-touch-target);
  padding: var(--jf-space-1) var(--jf-space-2); border: 0; background: var(--jf-color-ground); color: var(--jf-color-text);
  font: inherit; text-align: left; cursor: pointer;
}
.area-head:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.area-name { font-weight: var(--jf-weight-bold); }
.badge { margin-left: auto; padding: 0 var(--jf-space-1); border-radius: 999px; font-size: var(--jf-text-xs); font-weight: var(--jf-weight-semibold); background: var(--jf-color-border); color: var(--jf-color-text-muted); }
.badge.active { background: var(--jf-color-success-surface); color: var(--jf-color-success); }
.area-body { padding: var(--jf-space-1) 0 var(--jf-space-1); }
.area-body > .hint, .quick { padding: 0 var(--jf-space-2); }
.quick { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); margin-bottom: var(--jf-space-1); }
.grid-scroll { overflow-x: auto; }
.rights-grid { min-width: 34rem; }
.row > * { min-width: 0; }
.row {
  display: grid;
  grid-template-columns: minmax(8.5rem, 1fr) repeat(4, 3.25rem) 9.5rem 3rem;
  align-items: center;
  border-top: 1px solid var(--jf-color-border);
}
.row.head { border-top: 0; font-size: var(--jf-text-xs); font-weight: var(--jf-weight-semibold); color: var(--jf-color-text-muted); }
.row.head > span { padding: var(--jf-space-0-5) var(--jf-space-1); }
.row.head > span:first-child { padding-left: var(--jf-space-2); }
.row.focused { background: var(--jf-color-selected); }
.center { display: flex; justify-content: center; }
.object { width: 100%; display: flex; flex-direction: column; padding: var(--jf-space-1) var(--jf-space-2); border: 0; background: transparent; color: inherit; font: inherit; text-align: left; cursor: pointer; }
.object:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.object-name { font-weight: var(--jf-weight-semibold); }
.object-what { font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
.sensitive-tag { margin-left: var(--jf-space-0-5); padding: 0 var(--jf-space-0-5); border-radius: var(--jf-radius-sm); background: var(--jf-color-danger-surface); color: var(--jf-color-danger); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-medium); }
.box {
  width: 2rem; height: 2rem; display: inline-flex; align-items: center; justify-content: center;
  border: 2px solid var(--jf-color-border); border-radius: var(--jf-radius-sm); background: var(--jf-color-card);
  color: var(--jf-color-on-primary); cursor: pointer;
}
.box.small { width: 1.6rem; height: 1.6rem; }
.box.on { background: var(--jf-color-primary); border-color: var(--jf-color-primary); }
.box.changed, .pill.changed { box-shadow: 0 0 0 3px var(--jf-color-warning); }
.box:focus-visible, .pill:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.box:disabled, .pill:disabled { cursor: default; }
.none { color: var(--jf-color-text-muted); }
.extras { display: flex; flex-wrap: wrap; gap: var(--jf-space-0-5); padding: var(--jf-space-0-5) var(--jf-space-1); }
.pill {
  display: inline-flex; align-items: center; gap: var(--jf-space-0-5); min-height: 1.9rem; padding: 0 var(--jf-space-1);
  border: 1px dashed var(--jf-color-border); border-radius: 999px; background: var(--jf-color-card); color: var(--jf-color-primary);
  font: inherit; font-size: var(--jf-text-xs); cursor: pointer;
}
.pill.on { border-style: solid; border-color: var(--jf-color-primary); background: var(--jf-color-primary); color: var(--jf-color-on-primary); }
.pill i { font-size: 0.7rem; }
</style>
