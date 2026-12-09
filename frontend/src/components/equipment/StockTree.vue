<template>
  <div class="tree">
    <div class="tree__modes" role="radiogroup" aria-label="Ordnen nach">
      <button
        v-for="m in modes"
        :key="m.value"
        type="button"
        role="radio"
        class="tree__mode"
        :class="{ 'is-on': mode === m.value }"
        :aria-checked="mode === m.value"
        @click="setMode(m.value)"
      >
        {{ m.label }}
      </button>
    </div>
    <label class="tree__search">
      <i class="pi pi-search" aria-hidden="true"></i>
      <input v-model="search" type="search" placeholder="Im Baum suchen" aria-label="Im Baum suchen" />
    </label>
    <StateView v-if="state" :kind="state" @retry="load" />
    <ul v-else class="tree__list" role="tree" :aria-label="`Bestand ${modes.find((m) => m.value === mode)?.label}`">
      <template v-for="row in rows" :key="row.node.key">
        <li role="treeitem" :aria-level="row.level + 1" :aria-expanded="row.node.children.length ? isOpen(row.node.key) : undefined" :aria-selected="selected === row.node.key">
          <div class="tree__row" :class="{ 'is-selected': selected === row.node.key }" :style="{ paddingLeft: `${0.25 + row.level * 1}rem` }">
            <button
              v-if="row.node.children.length"
              type="button"
              class="tree__toggle"
              :aria-label="isOpen(row.node.key) ? `${row.node.label} zuklappen` : `${row.node.label} aufklappen`"
              @click="toggle(row.node.key)"
            >
              <i :class="isOpen(row.node.key) ? 'pi pi-chevron-down' : 'pi pi-chevron-right'" aria-hidden="true"></i>
            </button>
            <span v-else class="tree__spacer" aria-hidden="true"></span>
            <button type="button" class="tree__label" :class="`tree__label--${row.node.kind}`" @click="pick(row.node)">
              <span class="tree__text">{{ row.node.label }}</span>
              <span v-if="row.node.overdue" class="tree__badge tree__badge--over" :title="`${row.node.overdue} überfällig`">{{ row.node.overdue }}</span>
              <span v-else-if="row.node.due" class="tree__badge" :title="`${row.node.due} in 30 Tagen fällig`">{{ row.node.due }}</span>
              <span class="tree__count">{{ row.node.count.toLocaleString('de-DE') }}</span>
            </button>
          </div>
        </li>
      </template>
      <li v-if="!rows.length" class="tree__empty">{{ search ? 'Nichts gefunden.' : 'Keine Stücke.' }}</li>
    </ul>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import StateView, { stateForError, type StateKind } from '@/components/common/StateView.vue'
import { equipmentApi } from '@/api/equipment'
import type { TreeMode, TreeNode } from '@/types/equipment'
import { classifyApiError } from '@/utils/apiError'

/**
 * Bestandsbaum: nach Artikel (Gruppe → Artikel → Größe), Raum oder Fahrzeug (→ Geräteraum). Jeder Knoten trägt die
 * Filter, mit denen die Liste genau seine Stücke zeigt; Zahlen in Orange = in 30 Tagen fällig, Rot = überfällig.
 */
const props = defineProps<{ selected?: string | null; reloadKey?: number }>()
const emit = defineEmits<{ select: [node: TreeNode] }>()

const modes: { value: TreeMode; label: string }[] = [
  { value: 'article', label: 'Artikel' },
  { value: 'room', label: 'Lagerplatz' },
  { value: 'vehicle', label: 'Fahrzeug' },
]
const stored = (() => { try { return localStorage.getItem('equipment.treeMode') as TreeMode | null } catch { return null } })()
const mode = ref<TreeMode>(stored && modes.some((m) => m.value === stored) ? stored : 'article')
const nodes = ref<TreeNode[]>([])
const state = ref<StateKind | null>('loading')
const open = ref(new Set<string>())
const search = ref('')

async function load() {
  state.value = 'loading'
  try {
    nodes.value = (await equipmentApi.tree(mode.value)).data
    state.value = null
  } catch (error) {
    state.value = stateForError(classifyApiError(error))
  }
}
function setMode(value: TreeMode) {
  mode.value = value
  try { localStorage.setItem('equipment.treeMode', value) } catch { /* nur Komfort */ }
  open.value = new Set()
  void load()
}
function isOpen(key: string) {
  return open.value.has(key) || Boolean(search.value.trim())
}
function toggle(key: string) {
  const next = new Set(open.value)
  if (next.has(key)) next.delete(key)
  else next.add(key)
  open.value = next
}
function pick(node: TreeNode) {
  if (node.children.length && !open.value.has(node.key)) toggle(node.key)
  emit('select', node)
}

/** Sichtbare Zeilen: aufgeklappte Äste; bei Suche alle Äste mit Treffer. */
const rows = computed(() => {
  const term = search.value.trim().toLocaleLowerCase('de')
  const out: { node: TreeNode; level: number }[] = []
  const matches = (n: TreeNode): boolean => !term || n.label.toLocaleLowerCase('de').includes(term) || n.children.some(matches)
  const walk = (list: TreeNode[], level: number) => {
    for (const n of list) {
      if (!matches(n)) continue
      out.push({ node: n, level })
      if (n.children.length && isOpen(n.key)) walk(n.children, level + 1)
    }
  }
  walk(nodes.value, 0)
  return out
})

watch(() => props.reloadKey, () => void load())
onMounted(load)
</script>

<style scoped>
.tree { display: grid; gap: var(--jf-space-1); align-content: start; }
.tree__modes { display: flex; gap: 2px; padding: 3px; border-radius: var(--jf-radius-md); background: var(--jf-color-ground); }
.tree__mode { flex: 1; min-height: 2.25rem; border: 0; border-radius: var(--jf-radius-sm, 6px); background: transparent; color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); cursor: pointer; }
.tree__mode.is-on { background: var(--jf-color-card); box-shadow: 0 0 0 1px var(--jf-color-border); }
.tree__mode:focus-visible { outline: var(--jf-focus-ring); }
.tree__search { display: flex; align-items: center; gap: var(--jf-space-1); min-height: 2.5rem; padding: 0 var(--jf-space-1); border: 1px solid var(--p-form-field-border-color); border-radius: var(--jf-radius-md); background: var(--p-form-field-background); color: var(--jf-color-text-muted); }
.tree__search input { flex: 1; min-width: 0; border: 0; background: transparent; color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); }
.tree__search input:focus { outline: 0; }
.tree__search:focus-within { outline: var(--jf-focus-ring); outline-offset: 2px; }
.tree__list { list-style: none; margin: 0; padding: 0; display: grid; gap: 1px; max-height: calc(100vh - 16rem); overflow: auto; }
.tree__row { display: flex; align-items: center; border-radius: var(--jf-radius-md); }
.tree__row:hover { background: var(--surface-hover); }
.tree__row.is-selected { background: var(--jf-color-selected); }
.tree__toggle, .tree__spacer { flex: none; width: 1.75rem; height: 2.25rem; }
.tree__toggle { border: 0; background: none; color: var(--jf-color-text-muted); cursor: pointer; border-radius: var(--jf-radius-md); }
.tree__toggle:focus-visible, .tree__label:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.tree__label { flex: 1; min-width: 0; display: flex; align-items: center; gap: var(--jf-space-1); min-height: 2.25rem; padding: 0 var(--jf-space-1) 0 0; border: 0; background: none; color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); text-align: left; cursor: pointer; }
.tree__label--group, .tree__label--room, .tree__label--vehicle { font-weight: var(--jf-weight-semibold); }
.tree__text { flex: 1; min-width: 0; overflow-wrap: anywhere; }
.tree__count { font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); min-width: 2rem; text-align: right; }
.tree__badge { font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); padding: 1px 7px; border-radius: 999px; background: var(--jf-color-warning-surface); color: var(--jf-color-warning); }
.tree__badge--over { background: var(--jf-color-danger-surface); color: var(--jf-color-danger); }
.tree__empty { padding: var(--jf-space-1); color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
</style>
