<template>
  <div class="library">
    <header class="library__header">
      <div>
        <p class="library__eyebrow">Ausbildung</p>
        <h1 class="library__title">Übungsbibliothek</h1>
      </div>
      <div v-if="canManage || canCreate" class="library__header-actions">
        <Button v-if="canManage" label="Verwalten" icon="pi pi-folder" severity="secondary" outlined @click="showManage = true" />
        <RouterLink v-if="canCreate" :to="{ name: 'training-library-new' }" class="p-button p-component library__new">
          <i class="pi pi-plus" aria-hidden="true"></i>
          <span>Neuer Baustein</span>
        </RouterLink>
      </div>
    </header>

    <section class="library__search" aria-label="Suche">
      <div class="library__search-field">
        <i class="pi pi-search" aria-hidden="true"></i>
        <label for="library-search" class="sr-only">Bibliothek durchsuchen</label>
        <input
          id="library-search"
          ref="searchInput"
          v-model="search"
          type="search"
          autocomplete="off"
          placeholder="Bausteine, Inhalte, Tags und Material durchsuchen …"
        />
        <kbd v-if="!search" class="library__kbd" aria-hidden="true">{{ shortcutLabel }}</kbd>
        <Button v-else icon="pi pi-times" text rounded aria-label="Suche leeren" @click="search = ''" />
      </div>

      <div class="library__chips" role="group" aria-label="Kategorie">
        <button type="button" class="library__chip" :aria-pressed="category === null" @click="category = null">
          Alle <span class="library__chip-count">{{ categoryTotal }}</span>
        </button>
        <button
          v-for="option in categoryOptions"
          :key="option.id"
          type="button"
          class="library__chip"
          :aria-pressed="category === option.id"
          :style="option.style"
          @click="category = category === option.id ? null : option.id"
        >
          <span class="library__dot" aria-hidden="true"></span>
          {{ option.name }} <span class="library__chip-count">{{ option.count }}</span>
        </button>
      </div>

      <div v-if="activeFilters.length" class="library__active" aria-label="Aktive Filter">
        <span class="library__active-label">Aktive Filter:</span>
        <span v-for="chip in activeFilters" :key="chip.key" class="library__active-chip">
          {{ chip.label }}
          <Button icon="pi pi-times" text rounded size="small" :aria-label="`Filter ${chip.label} entfernen`" @click="chip.remove()" />
        </span>
        <Button label="Alle Filter zurücksetzen" text size="small" @click="reset" />
      </div>
    </section>

    <div class="library__body">
      <LibraryFacetPanel
        v-model:tags="tags"
        v-model:duration="duration"
        v-model:usage="usage"
        v-model:origin="origin"
        class="library__facets"
        :facets="libraryStore.facets"
        :all-tags="libraryStore.tags"
      />

      <main class="library__results" aria-labelledby="library-result-count">
        <div class="library__toolbar">
          <p id="library-result-count" class="library__count" aria-live="polite">
            <strong>{{ libraryStore.totalCount }}</strong> {{ libraryStore.totalCount === 1 ? 'Baustein' : 'Bausteine' }}
          </p>
          <Button
            class="library__filter-toggle"
            :label="filterCount ? `Filter (${filterCount})` : 'Filter'"
            icon="pi pi-sliders-h"
            severity="secondary"
            outlined
            @click="showFilters = true"
          />
          <label class="library__sort">
            <span>Sortieren</span>
            <Select v-model="ordering" :options="ORDERING_OPTIONS" option-label="label" option-value="value" aria-label="Sortierung" />
          </label>
          <div class="library__views" role="group" aria-label="Ansicht">
            <Button icon="pi pi-th-large" :text="view !== 'grid'" :aria-pressed="view === 'grid'" aria-label="Kartenansicht" @click="view = 'grid'" />
            <Button icon="pi pi-list" :text="view !== 'list'" :aria-pressed="view === 'list'" aria-label="Listenansicht" @click="view = 'list'" />
          </div>
        </div>

        <Message v-if="libraryStore.error" severity="error" :closable="false">{{ libraryStore.error }}</Message>

        <div v-if="libraryStore.loading && !blocks.length" class="library__state" role="status">
          <ProgressSpinner style="width: 2.5rem; height: 2.5rem" aria-label="Bausteine werden geladen" />
        </div>

        <section v-else-if="!blocks.length && !libraryStore.error" class="library__empty">
          <i class="pi pi-search" aria-hidden="true"></i>
          <h2>{{ emptyTitle }}</h2>
          <p v-if="filterCount || search">Prüfe die Schreibweise oder entferne einzelne Filter.</p>
          <div class="library__empty-actions">
            <Button v-if="filterCount" label="Filter entfernen" severity="secondary" outlined @click="clearFacets" />
            <RouterLink
              v-if="canCreate"
              :to="{ name: 'training-library-new', query: search ? { title: search.trim() } : {} }"
              class="p-button p-component"
            >
              {{ search ? `Baustein „${search.trim()}“ anlegen` : 'Ersten Baustein anlegen' }}
            </RouterLink>
          </div>
        </section>

        <div v-else-if="view === 'grid'" class="library__grid" :aria-busy="libraryStore.loading">
          <LibraryBlockCard v-for="block in blocks" :key="block.id" :block="block" @open="openBlock(block.id)" />
        </div>

        <div v-else class="library__table-wrap" :aria-busy="libraryStore.loading">
          <table class="library__table">
            <thead>
              <tr><th scope="col">Baustein</th><th scope="col">Kategorie</th><th scope="col">Dauer</th><th scope="col">Tags</th><th scope="col">Verwendet</th></tr>
            </thead>
            <tbody>
              <tr v-for="block in blocks" :key="block.id">
                <th scope="row">
                  <button type="button" class="library__row-link" @click="openBlock(block.id)">{{ block.title }}</button>
                  <span v-if="block.description" class="library__row-desc">{{ block.description }}</span>
                </th>
                <td>{{ block.category_name ?? '–' }}</td>
                <td class="library__nowrap">{{ formatDuration(block.default_duration_minutes) }}</td>
                <td>{{ block.tags.map((t) => t.name).join(', ') || '–' }}</td>
                <td class="library__nowrap">{{ usageLabel(block) }}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <Paginator
          v-if="libraryStore.totalCount > LIBRARY_PAGE_SIZE"
          :rows="LIBRARY_PAGE_SIZE"
          :total-records="libraryStore.totalCount"
          :first="(page - 1) * LIBRARY_PAGE_SIZE"
          @page="page = $event.page + 1"
        />
      </main>
    </div>

    <Drawer v-model:visible="showFilters" position="bottom" header="Filter" class="library__filter-drawer">
      <LibraryFacetPanel
        v-model:tags="tags"
        v-model:duration="duration"
        v-model:usage="usage"
        v-model:origin="origin"
        :facets="libraryStore.facets"
        :all-tags="libraryStore.tags"
      />
      <template #footer>
        <Button :label="`${libraryStore.totalCount} Bausteine anzeigen`" class="w-full" @click="showFilters = false" />
      </template>
    </Drawer>

    <LibraryBlockDrawer
      :block-id="openBlockId"
      :can-delete="canDelete"
      @close="closeBlock"
      @deleted="onDeleted"
    />
    <LibraryManageDrawer v-model:visible="showManage" @changed="reload" />
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'
import Drawer from 'primevue/drawer'
import Message from 'primevue/message'
import Paginator from 'primevue/paginator'
import ProgressSpinner from 'primevue/progressspinner'
import Select from 'primevue/select'
import LibraryBlockCard from '@/components/training/molecules/LibraryBlockCard.vue'
import LibraryBlockDrawer from '@/components/training/organisms/LibraryBlockDrawer.vue'
import LibraryFacetPanel from '@/components/training/organisms/LibraryFacetPanel.vue'
import LibraryManageDrawer from '@/components/training/organisms/LibraryManageDrawer.vue'
import { safeBlockColor } from '@/components/training/utils/blockColor'
import { formatDuration } from '@/components/training/utils/duration'
import { usageLabel } from '@/components/training/utils/libraryLabels'
import {
  DURATION_LABELS, LIBRARY_PAGE_SIZE, ORDERING_OPTIONS, ORIGIN_LABELS, USAGE_LABELS, useLibraryQuery,
} from '@/composables/useLibraryQuery'
import { useLibraryStore } from '@/stores/library'

const route = useRoute()
const router = useRouter()
const libraryStore = useLibraryStore()
const { search, category, tags, duration, usage, origin, ordering, page, view, apiQuery, filterCount, reset } = useLibraryQuery()

// Reading is open to everyone signed in. The backend reports what the page may offer
// (department roles may add blocks, PR #35) and still decides every write.
const canCreate = computed(() => libraryStore.facets?.rights.create ?? false)
const canManage = computed(() => libraryStore.facets?.rights.manage ?? false)
const canDelete = computed(() => libraryStore.facets?.rights.delete ?? false)

const searchInput = ref<HTMLInputElement | null>(null)
const showManage = ref(false)
const showFilters = ref(false)
const blocks = computed(() => libraryStore.blocks)
const shortcutLabel = /Mac|iPhone|iPad/.test(navigator.platform) ? '⌘ K' : 'Strg K'

const categoryOptions = computed(() =>
  libraryStore.categories.map((c) => {
    const color = safeBlockColor(c.color)
    return { id: c.id, name: c.name, count: libraryStore.facets?.categories[c.id] ?? 0, style: color ? { '--category-color': color } : {} }
  }),
)
const categoryTotal = computed(() => {
  const facets = libraryStore.facets
  if (!facets) return ''
  // "Alle" counts the search without the category filter.
  if (category.value === null) return facets.total
  return Object.values(facets.categories).reduce((sum, n) => sum + n, 0)
})

const tagName = (id: number) => libraryStore.tags.find((t) => t.id === id)?.name ?? `Tag ${id}`
const activeFilters = computed(() => [
  ...tags.value.map((id) => ({ key: `tag-${id}`, label: `#${tagName(id)}`, remove: () => { tags.value = tags.value.filter((t) => t !== id) } })),
  ...duration.value.map((key) => ({ key: `d-${key}`, label: DURATION_LABELS[key], remove: () => { duration.value = duration.value.filter((d) => d !== key) } })),
  ...usage.value.map((key) => ({ key: `u-${key}`, label: USAGE_LABELS[key], remove: () => { usage.value = usage.value.filter((u) => u !== key) } })),
  ...origin.value.map((key) => ({ key: `o-${key}`, label: ORIGIN_LABELS[key], remove: () => { origin.value = origin.value.filter((o) => o !== key) } })),
])

const emptyTitle = computed(() => {
  if (search.value.trim()) return `Kein Baustein zu „${search.value.trim()}“`
  if (filterCount.value) return 'Kein Baustein passt zu diesen Filtern'
  return 'Die Bibliothek ist noch leer'
})

function clearFacets() {
  category.value = null
  tags.value = []
  duration.value = []
  usage.value = []
  origin.value = []
}

// ── Loading ───────────────────────────────────────────────────────────────
let timer: ReturnType<typeof setTimeout> | null = null
function reload() {
  void libraryStore.search(apiQuery.value)
}
watch(apiQuery, () => {
  if (timer) clearTimeout(timer)
  timer = setTimeout(reload, 200)
}, { deep: true })

// ── Detail drawer (?block=<id>, so a block can be linked) ─────────────────
const openBlockId = computed(() => {
  const id = Number(route.query.block)
  return Number.isInteger(id) && id > 0 ? id : null
})
function openBlock(id: number) {
  void router.push({ query: { ...route.query, block: String(id) } })
}
function closeBlock() {
  const { block: _block, ...query } = route.query
  void router.replace({ query })
}
function onDeleted() {
  closeBlock()
  reload()
}

// ── Strg/⌘ + K focuses the search ─────────────────────────────────────────
function onKeydown(event: KeyboardEvent) {
  if (event.key.toLowerCase() !== 'k' || !(event.ctrlKey || event.metaKey)) return
  event.preventDefault()
  searchInput.value?.focus()
}

onMounted(() => {
  window.addEventListener('keydown', onKeydown)
  void Promise.all([libraryStore.fetchCategories(), libraryStore.fetchTags()])
  reload()
})
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown)
  if (timer) clearTimeout(timer)
})
</script>

<style scoped>
.library {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-3);
  max-width: 1360px;
  margin: 0 auto;
  padding: var(--jf-space-3) var(--jf-space-3) var(--jf-space-5);
  box-sizing: border-box;
}
.library__header { display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: var(--jf-space-2); }
.library__eyebrow { margin: 0; font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
.library__title { margin: 0; font-size: var(--jf-text-2xl); font-weight: var(--jf-weight-bold); }
.library__header-actions { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.library__new { display: inline-flex; align-items: center; gap: var(--jf-space-1); text-decoration: none; }

.library__search { display: flex; flex-direction: column; gap: var(--jf-space-2); }
.library__search-field {
  display: flex;
  align-items: center;
  gap: var(--jf-space-1-5);
  min-height: 3.5rem;
  padding: 0 var(--jf-space-1) 0 var(--jf-space-2);
  border: 1.5px solid var(--p-form-field-border-color);
  border-radius: var(--jf-radius-lg);
  background: var(--jf-color-card);
}
.library__search-field:focus-within { border-color: var(--jf-color-primary); box-shadow: 0 0 0 3px color-mix(in srgb, var(--jf-color-primary) 18%, transparent); }
.library__search-field .pi-search { color: var(--jf-color-text-muted); font-size: 1.15rem; }
.library__search-field input {
  flex: 1;
  min-width: 0;
  border: 0;
  outline: none;
  background: transparent;
  color: var(--jf-color-text);
  font: inherit;
  font-size: var(--jf-text-lg);
}
.library__kbd {
  padding: 0.15rem 0.45rem;
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-sm);
  background: var(--jf-color-ground);
  color: var(--jf-color-text-muted);
  font: inherit;
  font-size: var(--jf-text-xs);
  white-space: nowrap;
}

.library__chips { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.library__chip {
  --category-color: var(--jf-color-text-muted);
  display: inline-flex;
  align-items: center;
  gap: var(--jf-space-1);
  min-height: 2.5rem;
  padding: 0 var(--jf-space-1-5);
  border: 1px solid var(--jf-color-border);
  border-radius: 999px;
  background: var(--jf-color-card);
  color: var(--jf-color-text);
  font: inherit;
  cursor: pointer;
}
.library__chip[aria-pressed='true'] { border-color: var(--jf-color-text); background: var(--jf-color-text); color: var(--jf-color-card); font-weight: var(--jf-weight-semibold); }
.library__chip:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.library__chip-count { opacity: 0.75; font-variant-numeric: tabular-nums; }
.library__dot { width: 0.625rem; height: 0.625rem; border-radius: 50%; background: var(--category-color); }

.library__active { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1); }
.library__active-label { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.library__active-chip { display: inline-flex; align-items: center; padding-left: var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: 999px; background: var(--jf-color-card); font-size: var(--jf-text-sm); }

.library__body { display: flex; flex-wrap: wrap; align-items: flex-start; gap: var(--jf-space-3); }
.library__facets { flex: 1 1 15rem; max-width: 17.5rem; }
.library__results { flex: 999 1 35rem; min-width: 0; display: flex; flex-direction: column; gap: var(--jf-space-2); }
.library__toolbar { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1-5); }
.library__count { margin: 0 auto 0 0; }
.library__filter-toggle { display: none; }
.library__sort { display: flex; align-items: center; gap: var(--jf-space-1); color: var(--jf-color-text-muted); }
.library__views { display: flex; gap: 0.125rem; }

.library__grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(17.5rem, 1fr)); gap: var(--jf-space-2); }
.library__grid[aria-busy='true'], .library__table-wrap[aria-busy='true'] { opacity: 0.6; transition: opacity var(--jf-duration); }
.library__state { display: flex; justify-content: center; padding: var(--jf-space-5); }

.library__table-wrap { overflow-x: auto; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
.library__table { width: 100%; min-width: 46rem; border-collapse: collapse; }
.library__table th, .library__table td { padding: var(--jf-space-1-5) var(--jf-space-2); text-align: left; vertical-align: top; border-bottom: 1px solid var(--jf-color-border); font-weight: normal; }
.library__table thead th { font-size: var(--jf-text-xs); font-weight: var(--jf-weight-semibold); text-transform: uppercase; letter-spacing: 0.05em; color: var(--jf-color-text-muted); }
.library__table tbody tr:last-child > * { border-bottom: 0; }
.library__table td { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.library__table .library__nowrap { white-space: nowrap; }
.library__row-link { padding: 0; border: 0; background: none; color: var(--jf-color-text); font: inherit; font-weight: var(--jf-weight-semibold); text-align: left; cursor: pointer; }
.library__row-link:hover { text-decoration: underline; }
.library__row-desc { display: block; max-width: 28rem; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

.library__empty { display: flex; flex-direction: column; align-items: center; gap: var(--jf-space-1-5); padding: var(--jf-space-5) var(--jf-space-3); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); text-align: center; }
.library__empty .pi { font-size: 2.5rem; color: var(--jf-color-text-muted); }
.library__empty h2 { margin: 0; font-size: var(--jf-text-xl); }
.library__empty p { margin: 0; color: var(--jf-color-text-muted); }
.library__empty-actions { display: flex; flex-wrap: wrap; justify-content: center; gap: var(--jf-space-1); }

.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }

@media (max-width: 960px) {
  .library { padding: var(--jf-space-2) var(--jf-space-2) var(--jf-space-4); }
  .library__facets { display: none; }
  .library__filter-toggle { display: inline-flex; }
  .library__chips { flex-wrap: nowrap; overflow-x: auto; margin: 0 calc(-1 * var(--jf-space-2)); padding: 0 var(--jf-space-2); }
  .library__chip { flex-shrink: 0; }
  .library__kbd { display: none; }
}
</style>

<style>
.library__filter-drawer.p-drawer { height: auto; max-height: 85vh; border-radius: var(--jf-radius-lg) var(--jf-radius-lg) 0 0; }
.library__filter-drawer .facets { border: 0; padding: 0; }
</style>
