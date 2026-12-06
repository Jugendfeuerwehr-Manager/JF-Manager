<template>
  <div class="desk">
    <OverviewHeader :title="store.current?.title ?? 'Inventur'" subtitle="Zählplatz: Zahl tippen, Enter springt zur nächsten Zeile">
      <template #meta>
        <span v-if="store.current" class="desk__meta">
          {{ store.current.summary.counted }} / {{ store.current.summary.positions }} Positionen
          <template v-if="store.pendingSteps"> · {{ store.offline ? 'offline' : 'überträgt' }} ({{ store.pendingSteps }})</template>
        </span>
      </template>
      <template #actions>
        <Button label="Zählliste drucken" icon="pi pi-print" severity="secondary" outlined @click="router.push({ name: 'stocktaking-print', params: { id: countId } })" />
        <Button v-if="store.current?.can_book" label="Zur Prüfung" icon="pi pi-check-square" @click="router.push({ name: 'stocktaking-review', params: { id: countId } })" />
      </template>
    </OverviewHeader>

    <Message v-if="store.error" severity="error" :closable="true" @close="store.error = null">{{ store.error }}</Message>

    <div class="desk__layout">
      <nav class="desk__nav card" aria-label="Lagerorte">
        <span class="desk__label">Lagerorte</span>
        <button
          v-for="area in store.current?.areas ?? []"
          :key="area.id"
          type="button"
          class="desk__place"
          :aria-current="area.id === selectedId ? 'true' : undefined"
          @click="select(area.id)"
        >
          <span>{{ area.parent_name ? `${area.parent_name} › ` : '' }}{{ area.location_name }}</span>
          <small :class="{ ok: area.completed_at }">{{ area.completed_at ? 'fertig' : area.activity?.active && area.activity.by ? `${area.activity.by} · live` : `${area.counted}/${area.positions}` }}</small>
        </button>
      </nav>

      <main class="desk__main">
        <div class="desk__toolbar">
          <h2>{{ area?.location_name ?? 'Lagerort wählen' }}</h2>
          <form class="desk__search" @submit.prevent="scanOrSearch">
            <label class="sr-only" for="desk-search">Artikel oder Barcode</label>
            <i class="pi pi-search" aria-hidden="true"></i>
            <input id="desk-search" ref="searchInput" v-model="search" type="text" placeholder="Artikel suchen oder Barcode scannen" autocomplete="off" />
          </form>
          <Button v-if="area && !area.completed_at && isOpen" label="Lagerort abschließen" icon="pi pi-flag" size="small" :loading="store.saving" @click="completeArea" />
          <Button v-else-if="area?.completed_at && isOpen" label="Wieder öffnen" size="small" severity="secondary" outlined @click="reopenArea" />
        </div>

        <div class="desk__table card">
          <table>
            <thead>
              <tr><th>Artikel</th><th>Größe</th><th class="num">Gezählt</th><th>Soll</th><th>Gezählt von</th></tr>
            </thead>
            <tbody>
              <tr v-for="(entry, index) in tableRows" :key="entry.row.key" :class="{ current: index === focusIndex }">
                <td :class="{ quiet: index > 0 && tableRows[index - 1]!.article.item === entry.article.item }">{{ entry.article.name }}</td>
                <td>{{ entry.article.is_variant_parent ? entry.row.label : '–' }}</td>
                <td class="num">
                  <input
                    :ref="el => setInput(index, el as HTMLInputElement | null)"
                    :value="drafts[entry.row.key] ?? entry.row.value ?? ''"
                    :aria-label="`${entry.article.name} ${entry.row.label} gezählt`"
                    :class="{ counted: entry.row.value !== null }"
                    :disabled="!isOpen"
                    inputmode="numeric"
                    autocomplete="off"
                    @focus="focusIndex = index"
                    @input="drafts[entry.row.key] = ($event.target as HTMLInputElement).value.replace(/\D/g, '')"
                    @keydown="onKey($event, index, entry.row)"
                    @blur="commit(entry.row)"
                  />
                </td>
                <td class="muted">{{ expectedByKey[entry.row.key] ?? 'verdeckt' }}</td>
                <td class="muted">{{ countedByByKey[entry.row.key] ?? '–' }}</td>
              </tr>
              <tr v-if="!tableRows.length && !store.loading"><td colspan="5" class="muted">Hier erwartet das System nichts. Suche oben einen Artikel, um ihn zu zählen.</td></tr>
            </tbody>
          </table>
        </div>

        <ul class="desk__keys">
          <li><kbd>Enter</kbd> nächste Zeile</li>
          <li><kbd>↑</kbd> <kbd>↓</kbd> Zeile wechseln</li>
          <li><kbd>+</kbd> / <kbd>−</kbd> eins mehr/weniger</li>
          <li><kbd>Strg</kbd> + <kbd>Enter</kbd> Lagerort abschließen</li>
          <li>Ein Handscanner im Suchfeld springt zur Zeile und zählt +1.</li>
        </ul>
      </main>

      <aside class="desk__aside" aria-label="Assistent">
        <section v-if="nextArea" class="card assist">
          <span class="desk__label">Als Nächstes</span>
          <strong>{{ nextArea.location_name }}</strong>
          <span>{{ nextArea.positions - nextArea.counted }} Positionen offen</span>
          <Button label="Öffnen" size="small" text @click="select(nextArea.id)" />
        </section>
        <section v-if="uncountedHere" class="card assist assist--warn">
          <span class="desk__label">Noch offen hier</span>
          <span>{{ uncountedHere }} erwartete Position(en) sind noch nicht gezählt. Beim Abschließen gelten sie als 0.</span>
        </section>
        <section class="card assist">
          <span class="desk__label">Live</span>
          <p v-if="!live.length" class="muted">Gerade zählt niemand sonst.</p>
          <p v-for="entry in live" :key="entry.id" class="assist__live"><span class="dot" aria-hidden="true"></span>{{ entry.activity!.by }} · {{ entry.location_name }}</p>
        </section>
      </aside>
    </div>
    <ArticlePicker :visible="pickerOpen" @close="pickerOpen = false" @pick="pickArticle" />
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'
import Message from 'primevue/message'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import ArticlePicker from '@/components/stocktaking/organisms/ArticlePicker.vue'
import { useAreaCountRows } from '@/composables/useAreaCountRows'
import { positionKey, useStocktakingStore } from '@/stores/stocktaking'
import type { CatalogArticle, SizeRow } from '@/types/stocktaking'

const route = useRoute()
const router = useRouter()
const store = useStocktakingStore()
const countId = computed(() => Number(route.params.id))
const selectedId = ref<number | null>(route.query.ort ? Number(route.query.ort) : null)
const area = computed(() => store.current?.areas.find(a => a.id === selectedId.value) ?? null)
const isOpen = computed(() => store.current?.status === 'open')
const { articles, rowsFor, expectedByKey, countedByByKey, addArticle, load } = useAreaCountRows(area)

const search = ref('')
const searchInput = ref<HTMLInputElement | null>(null)
const pickerOpen = ref(false)
const focusIndex = ref(0)
const drafts = ref<Record<string, string>>({})
const inputs: (HTMLInputElement | null)[] = []

const tableRows = computed(() => articles.value.flatMap(article => rowsFor(article).map(row => ({ article, row }))))
const uncountedHere = computed(() => store.positions.filter(p => p.counted === null).length)
const nextArea = computed(() => store.current?.areas.find(a => !a.completed_at && a.id !== selectedId.value && !a.assigned_to) ?? null)
const live = computed(() => (store.current?.areas ?? []).filter(a => a.activity?.active && a.activity.by))

function setInput(index: number, el: HTMLInputElement | null) {
  inputs[index] = el
}

function focusRow(index: number) {
  const target = Math.max(0, Math.min(index, tableRows.value.length - 1))
  focusIndex.value = target
  void nextTick(() => {
    inputs[target]?.focus()
    inputs[target]?.select()
  })
}

function commit(row: SizeRow) {
  const draft = drafts.value[row.key]
  if (draft === undefined) return
  delete drafts.value[row.key]
  if (draft === '' || Number(draft) === row.value) return
  store.step({ location: row.location, item: row.item, item_variant: row.item_variant, quantity: Number(draft) })
}

function bump(row: SizeRow, delta: number) {
  delete drafts.value[row.key]
  store.step({ location: row.location, item: row.item, item_variant: row.item_variant, delta })
}

function onKey(event: KeyboardEvent, index: number, row: SizeRow) {
  if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
    event.preventDefault()
    commit(row)
    void completeArea()
  } else if (event.key === 'Enter' || event.key === 'ArrowDown') {
    event.preventDefault()
    commit(row)
    focusRow(index + 1)
  } else if (event.key === 'ArrowUp') {
    event.preventDefault()
    commit(row)
    focusRow(index - 1)
  } else if (event.key === '+') {
    event.preventDefault()
    bump(row, 1)
  } else if (event.key === '-') {
    event.preventDefault()
    bump(row, -1)
  }
}

async function scanOrSearch() {
  const code = search.value.trim()
  if (!code) return
  search.value = ''
  const found = await store.lookup(code)
  if (found?.location) {
    select(found.location.area)
    return
  }
  const hit = found?.results.find(result => !result.is_variant_parent)
  if (hit && area.value) {
    addArticle(hit.item)
    await store.loadCatalog([hit.item])
    const key = positionKey(area.value.location, hit.item, hit.item_variant)
    const index = tableRows.value.findIndex(entry => entry.row.key === key)
    store.step({ location: area.value.location, item: hit.item_variant ? null : hit.item, item_variant: hit.item_variant, delta: 1 })
    if (index >= 0) focusRow(index)
    return
  }
  // No code: search by name.
  pickerOpen.value = true
}

function pickArticle(article: CatalogArticle) {
  pickerOpen.value = false
  addArticle(article.item)
  void nextTick(() => {
    const index = tableRows.value.findIndex(entry => entry.article.item === article.item)
    if (index >= 0) focusRow(index)
  })
}

function select(id: number) {
  selectedId.value = id
  void router.replace({ query: { ...route.query, ort: String(id) } })
}

async function completeArea() {
  if (!area.value) return
  if (await store.completeArea(area.value.id)) {
    await store.loadCount(countId.value, { quiet: true })
    await load()
  }
}

async function reopenArea() {
  if (!area.value) return
  if (await store.reopenArea(area.value.id)) await store.loadCount(countId.value, { quiet: true })
}

watch(area, async (next, previous) => {
  if (!next || next.id === previous?.id) return
  drafts.value = {}
  await load()
  focusRow(0)
})

let timer: ReturnType<typeof setInterval> | undefined
onMounted(async () => {
  await store.loadCount(countId.value)
  if (!selectedId.value) selectedId.value = store.current?.areas.find(a => !a.completed_at)?.id ?? store.current?.areas[0]?.id ?? null
  timer = setInterval(() => void store.loadCount(countId.value, { quiet: true }), 20000)
})
onBeforeUnmount(() => clearInterval(timer))
</script>

<style scoped>
.desk { display: flex; flex-direction: column; gap: var(--jf-space-2); }
.desk__meta { color: var(--jf-color-text-muted); }
.card { background: var(--jf-color-card); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); }
.desk__layout { display: flex; flex-wrap: wrap; gap: var(--jf-space-2); align-items: flex-start; }
.desk__nav { flex: 1 1 13rem; max-width: 16rem; padding: var(--jf-space-1); display: flex; flex-direction: column; gap: 2px; }
.desk__label { font-size: var(--jf-text-xs); font-weight: var(--jf-weight-semibold); text-transform: uppercase; letter-spacing: 0.04em; color: var(--jf-color-text-muted); padding: var(--jf-space-0-5) var(--jf-space-1); }
.desk__place {
  font: inherit;
  text-align: left;
  display: flex;
  justify-content: space-between;
  gap: var(--jf-space-1);
  padding: var(--jf-space-1);
  border: 0;
  border-radius: var(--jf-radius-md);
  background: none;
  color: var(--jf-color-text);
  cursor: pointer;
}
.desk__place[aria-current='true'] { background: var(--jf-color-selected); color: var(--jf-color-selected-text); font-weight: var(--jf-weight-semibold); }
.desk__place small { color: var(--jf-color-text-muted); white-space: nowrap; }
.desk__place small.ok { color: var(--jf-color-success); }
.desk__main { flex: 999 1 34rem; min-width: 0; display: flex; flex-direction: column; gap: var(--jf-space-1-5); }
.desk__toolbar { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1-5); }
.desk__toolbar h2 { margin: 0; flex: 1 1 12rem; font-size: var(--jf-text-xl); }
.desk__search {
  flex: 0 1 20rem;
  display: flex;
  align-items: center;
  gap: var(--jf-space-1);
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-md);
  background: var(--jf-color-card);
  padding: 0 var(--jf-space-1-5);
  min-height: 2.5rem;
}
.desk__search input { font: inherit; border: 0; outline: none; flex: 1; min-width: 0; background: transparent; color: inherit; }
.desk__table { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; min-width: 34rem; font-size: var(--jf-text-sm); }
th { text-align: left; font-size: var(--jf-text-xs); text-transform: uppercase; letter-spacing: 0.04em; color: var(--jf-color-text-muted); padding: var(--jf-space-1-5) var(--jf-space-2); border-bottom: 1px solid var(--jf-color-border); }
td { padding: var(--jf-space-0-5) var(--jf-space-2); border-bottom: 1px solid var(--jf-color-border); }
td.quiet { color: transparent; }
tr.current { background: var(--jf-color-selected); }
.num { width: 7rem; }
td input {
  font: inherit;
  font-weight: var(--jf-weight-bold);
  width: 4.5rem;
  min-height: 2.25rem;
  text-align: right;
  padding: 0 var(--jf-space-1);
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-md);
  background: var(--jf-color-card);
  color: inherit;
}
td input.counted { border-color: color-mix(in srgb, var(--jf-color-success) 40%, transparent); background: var(--jf-color-success-surface); }
td input:focus { outline: none; border: 2px solid var(--jf-color-primary); background: var(--jf-color-card); }
.muted { color: var(--jf-color-text-muted); }
.desk__keys { list-style: none; margin: 0; padding: 0; display: flex; flex-wrap: wrap; gap: var(--jf-space-1) var(--jf-space-2); font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
kbd { font-family: var(--jf-font-mono); background: var(--jf-color-card); border: 1px solid var(--jf-color-border); border-radius: 4px; padding: 1px 6px; }
.desk__aside { flex: 1 1 16rem; max-width: 20rem; display: flex; flex-direction: column; gap: var(--jf-space-1-5); }
.assist { padding: var(--jf-space-2); display: flex; flex-direction: column; gap: var(--jf-space-0-5); font-size: var(--jf-text-sm); }
.assist .desk__label { padding: 0; }
.assist strong { font-size: var(--jf-text-md); }
.assist--warn { background: var(--jf-color-warning-surface); border-color: color-mix(in srgb, var(--jf-color-warning) 40%, transparent); color: var(--jf-color-warning); }
.assist p { margin: 0; }
.assist__live { display: flex; align-items: center; gap: var(--jf-space-1); }
.dot { width: 8px; height: 8px; border-radius: 999px; background: var(--jf-color-success); }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
</style>
