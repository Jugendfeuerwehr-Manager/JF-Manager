<template>
  <div class="permission-matrix">
    <div class="tools">
      <label class="search">
        <i class="pi pi-search" aria-hidden="true" />
        <input v-model="search" type="search" aria-label="Rechte suchen" placeholder="Rechte suchen, z. B. Gesundheit" />
      </label>
      <button v-if="hasTechnical" type="button" class="link" :aria-pressed="showTechnical" @click="showTechnical = !showTechnical">
        {{ showTechnical ? 'Systeminterne ausblenden' : 'Systeminterne zeigen' }}
      </button>
    </div>
    <LevelLegend />

    <p v-if="!visibleAreas.length" class="muted">Dazu gibt es kein Recht.</p>

    <section v-for="area in visibleAreas" :key="area.key" class="area">
      <button type="button" class="area-head" :aria-expanded="isOpen(area.key)" :aria-controls="`${idPrefix}-${area.key}`" @click="toggle(openAreas, area.key)">
        <span class="area-text">
          <strong>{{ area.label }}</strong>
          <small>{{ area.summary }}</small>
        </span>
        <i class="pi pi-chevron-down chevron" :class="{ open: isOpen(area.key) }" aria-hidden="true" />
      </button>

      <div v-if="isOpen(area.key)" :id="`${idPrefix}-${area.key}`">
        <p v-if="area.technical" class="muted hint">Systeminterne Rechte werden normalerweise nicht vergeben.</p>
        <div v-for="object in area.objects" :key="object.key" class="object">
          <div class="object-head">
            <div class="object-text">
              <span class="object-name">
                {{ object.label }}
                <span v-if="object.changed" class="changed"><i class="pi pi-circle-fill" aria-hidden="true" />geändert</span>
              </span>
              <small>{{ object.what }}</small>
            </div>
            <span v-if="readonly && object.levels.length > 1" class="word"><LevelIcons :level="object.level" />{{ LEVEL_LABELS[object.level] }}</span>
            <LevelControl
              v-else-if="object.levels.length > 1"
              :level="object.level"
              :levels="object.levels"
              :label="`Rechte für ${object.label}`"
              @select="setLevel(object.rights, $event)"
            />
          </div>

          <p v-if="object.level === 'custom' && !readonly" class="muted custom">
            <LevelIcons level="custom" />Eigene Auswahl: {{ object.chosen.join(', ') }}
          </p>

          <div v-if="object.extras.length" class="extras" role="group" :aria-label="`Zusätzliche Rechte für ${object.label}`">
            <button
              v-for="extra in object.extras"
              :key="extra.name"
              type="button"
              class="chip"
              :aria-pressed="isOn(extra.name)"
              :disabled="readonly"
              :title="extra.allows"
              @click="flip(extra.name)"
            >
              <i class="pi" :class="isOn(extra.name) ? 'pi-check' : 'pi-plus'" aria-hidden="true" />
              {{ extra.label }}
              <i v-if="extra.sensitive" class="pi pi-lock sensitive" aria-hidden="true" /><span v-if="extra.sensitive" class="sr-only">, besonders geschützt</span>
            </button>
          </div>

          <button type="button" class="link details-toggle" :aria-expanded="openDetails.includes(object.key)" @click="toggle(openDetails, object.key)">
            {{ openDetails.includes(object.key) ? 'Erklärung schließen' : 'Was heißt das genau?' }}
          </button>
          <ul v-if="openDetails.includes(object.key)" class="details">
            <li v-for="right in object.rights" :key="right.name">
              <div class="detail-text">
                <strong>{{ right.label }}<span v-if="right.sensitive" class="sensitive-tag"><i class="pi pi-lock" aria-hidden="true" />sensibel</span></strong>
                <span>{{ right.allows }}</span>
                <span v-if="right.not_allows" class="muted">Nicht dabei: {{ right.not_allows }}</span>
                <span v-if="right.needs.length" class="muted">Setzt voraus: {{ right.needs.map(name => rightTitle(name, index)).join(', ') }}</span>
                <code>{{ right.name }}</code>
              </div>
              <ToggleSwitch :model-value="isOn(right.name)" :disabled="readonly" :aria-label="`${object.label}: ${right.label}`" @update:model-value="flip(right.name)" />
            </li>
          </ul>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import ToggleSwitch from 'primevue/toggleswitch'
import LevelIcons from '@/components/rights/atoms/LevelIcons.vue'
import LevelLegend from '@/components/rights/atoms/LevelLegend.vue'
import LevelControl from '@/components/rights/molecules/LevelControl.vue'
import type { CatalogArea, CatalogRight } from '@/types/permission-catalog'
import { applyLevel, LEVEL_LABELS, levelOf, levelsOf, rightTitle, toggleRight, type IndexedRight, type RightsLevel } from '@/utils/permissionMatrix'

/** Every right in plain words: a level per object, extra rights as chips, the single rights on request. */
interface Props {
  areas: CatalogArea[]
  index: Map<string, IndexedRight>
  selected: string[]
  /** Saved state; objects that differ are marked. */
  saved?: string[]
  readonly?: boolean
  /** Rights that are set elsewhere (e.g. organisation scope) and stay hidden here. */
  hidden?: string[]
  idPrefix?: string
  initiallyOpen?: string[]
}

const props = withDefaults(defineProps<Props>(), {
  saved: () => [],
  readonly: false,
  hidden: () => [],
  idPrefix: 'rights',
  initiallyOpen: () => [],
})
const emit = defineEmits<{ 'update:selected': [value: string[]] }>()

const search = ref('')
const showTechnical = ref(false)
const openAreas = ref<string[]>([...props.initiallyOpen])
const openDetails = ref<string[]>([])

const selectedSet = computed(() => new Set(props.selected))
const savedSet = computed(() => new Set(props.saved))
const hiddenSet = computed(() => new Set(props.hidden))
const hasTechnical = computed(() => props.areas.some(area => area.technical))

const isOn = (name: string) => selectedSet.value.has(name)
const isOpen = (key: string) => openAreas.value.includes(key) || search.value.trim() !== ''

function toggle(keys: string[], key: string) {
  const position = keys.indexOf(key)
  if (position >= 0) keys.splice(position, 1)
  else keys.push(key)
}

function matches(right: CatalogRight, objectText: string, query: string) {
  return `${objectText} ${right.label} ${right.allows} ${right.name}`.toLocaleLowerCase('de').includes(query)
}

const visibleAreas = computed(() => {
  const query = search.value.trim().toLocaleLowerCase('de')
  return props.areas
    .filter(area => !area.technical || showTechnical.value)
    .map(area => {
      const objects = area.objects
        .map(object => ({ object, rights: object.rights.filter(right => !hiddenSet.value.has(right.name)) }))
        .filter(({ object, rights }) => rights.some(right => !query || matches(right, `${object.label} ${object.what}`, query)))
        .map(({ object, rights }) => ({
          key: object.key,
          label: object.label,
          what: object.what,
          rights,
          extras: rights.filter(right => right.action === 'extra'),
          levels: levelsOf(rights),
          level: levelOf(rights, selectedSet.value),
          chosen: rights.filter(right => right.action !== 'extra' && isOn(right.name)).map(right => right.label),
          active: rights.some(right => isOn(right.name)),
          changed: rights.some(right => isOn(right.name) !== savedSet.value.has(right.name)),
        }))
      return { key: area.key, label: area.label, technical: area.technical, objects, summary: summaryOf(objects) }
    })
    .filter(area => area.objects.length)
})

function summaryOf(objects: { label: string; active: boolean }[]) {
  const active = objects.filter(object => object.active).map(object => object.label)
  if (!active.length) return 'Nichts erlaubt'
  if (active.length === objects.length && active.length > 3) return 'In allen Bereichen etwas erlaubt'
  const shown = active.slice(0, 3).join(', ')
  return active.length > 3 ? `${shown} und ${active.length - 3} weitere` : shown
}

function setLevel(rights: CatalogRight[], level: RightsLevel) {
  if (props.readonly) return
  emit('update:selected', [...applyLevel(props.selected, rights, level, props.index)].sort())
}

function flip(name: string) {
  if (props.readonly) return
  emit('update:selected', [...toggleRight(props.selected, name, !isOn(name), props.index)].sort())
}
</script>

<style scoped>
.permission-matrix { display: flex; flex-direction: column; min-width: 0; }
.tools { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1) var(--jf-space-2); margin-bottom: var(--jf-space-1-5); }
.search { flex: 1 1 14rem; display: flex; align-items: center; gap: var(--jf-space-1); min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1-5); border: 1px solid var(--p-form-field-border-color); border-radius: var(--jf-radius-md); background: var(--p-form-field-background); color: var(--jf-color-text-muted); }
.search:focus-within { outline: var(--jf-focus-ring); outline-offset: 2px; }
.search input { flex: 1; min-width: 0; border: 0; outline: 0; background: transparent; color: var(--jf-color-text); font: inherit; }
.link { min-height: var(--jf-touch-target); padding: 0; border: 0; background: transparent; color: var(--jf-color-primary); font: inherit; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); cursor: pointer; }
.link:focus-visible, .chip:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; border-radius: var(--jf-radius-sm); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.area { border-top: 1px solid var(--jf-color-border); }
.area:first-of-type { margin-top: var(--jf-space-1-5); }
.area-head { display: flex; align-items: center; gap: var(--jf-space-1-5); width: 100%; min-height: 3.75rem; padding: var(--jf-space-1) 0; border: 0; background: transparent; color: var(--jf-color-text); font: inherit; text-align: left; cursor: pointer; }
.area-head:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.area-text { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.area-text strong { font-weight: var(--jf-weight-semibold); }
small { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.chevron { color: var(--jf-color-text-muted); transition: transform var(--jf-duration); }
.chevron.open { transform: rotate(180deg); }
.hint { padding-bottom: var(--jf-space-1); }
.object { margin: 0 calc(-1 * var(--object-bleed, 0px)); padding: var(--jf-space-1-5) var(--object-bleed, 0px) var(--jf-space-0-5); border-top: 1px solid var(--jf-color-border); }
.object-head { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1) var(--jf-space-2); }
.object-text { flex: 1 1 12rem; min-width: 0; display: flex; flex-direction: column; }
.object-head > .level-control { flex: 1 1 18rem; }
.object-name { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1); font-weight: var(--jf-weight-semibold); }
.changed { display: inline-flex; align-items: center; gap: 4px; color: var(--jf-color-info); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-semibold); }
.changed i { font-size: 0.5rem; }
.word { display: inline-flex; align-items: center; gap: var(--jf-space-1); font-weight: var(--jf-weight-medium); }
.custom { display: flex; align-items: center; gap: var(--jf-space-1); margin-top: var(--jf-space-1); }
.extras { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); margin-top: var(--jf-space-1-5); }
.chip { display: inline-flex; align-items: center; gap: 6px; min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1-5); border: 1px solid var(--p-form-field-border-color); border-radius: var(--jf-radius-md); background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); cursor: pointer; }
.chip[aria-pressed='true'] { border-color: var(--jf-color-primary); background: var(--jf-color-selected); color: var(--jf-color-selected-text); }
.chip:disabled { cursor: default; }
.chip i { font-size: 0.85rem; }
.sensitive { color: var(--jf-color-warning); }
.sensitive-tag { display: inline-flex; align-items: center; gap: 4px; margin-left: var(--jf-space-1); color: var(--jf-color-warning); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-semibold); }
.sensitive-tag i { font-size: 0.75rem; }
.details { margin: 0 0 var(--jf-space-1); padding: 0 var(--jf-space-1-5); border-radius: var(--jf-radius-md); background: var(--jf-color-ground); list-style: none; }
.details li { display: flex; align-items: center; gap: var(--jf-space-2); padding: var(--jf-space-1) 0; }
.details li + li { border-top: 1px solid var(--jf-color-border); }
.detail-text { flex: 1; min-width: 0; display: flex; flex-direction: column; font-size: var(--jf-text-sm); }
code { color: var(--jf-color-text-muted); font-family: var(--jf-font-mono); font-size: var(--jf-text-xs); overflow-wrap: anywhere; }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
</style>
