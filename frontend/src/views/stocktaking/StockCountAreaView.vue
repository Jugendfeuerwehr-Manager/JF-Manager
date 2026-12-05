<template>
  <div class="count-page">
    <CountScreenHeader
      :title="area?.location_name ?? 'Lagerort'"
      :kicker="area?.parent_name ?? store.current?.title ?? ''"
      :back="{ name: 'stocktaking-overview', params: { id: countId } }"
      back-label="Zurück zur Übersicht"
    >
      <template #actions>
        <button v-if="isOpen && !area?.completed_at" type="button" class="small-button" :disabled="store.saving" @click="finish">Fertig</button>
        <RouterLink v-else-if="area" class="small-button" :to="{ name: 'stocktaking-finish-area', params: { id: countId, areaId: area.id } }">Abgleich</RouterLink>
      </template>
    </CountScreenHeader>

    <main class="count-main">
      <Message v-if="store.error" severity="error" :closable="true" @close="store.error = null">{{ store.error }}</Message>
      <Message v-if="area?.completed_at" severity="info" :closable="false">
        Dieser Lagerort ist abgeschlossen, das Soll ist aufgedeckt. Du kannst trotzdem weiter zählen.
      </Message>

      <label class="search">
        <span class="sr-only">Artikel suchen</span>
        <i class="pi pi-search" aria-hidden="true"></i>
        <input v-model="filter" type="search" placeholder="Was liegt vor dir? Artikel suchen" />
        <RouterLink class="search__scan" :to="{ name: 'stocktaking-scan', params: { id: countId }, query: { ort: areaId } }" aria-label="Scannen">
          <i class="pi pi-qrcode" aria-hidden="true"></i>
        </RouterLink>
      </label>

      <ProgressSpinner v-if="store.loading && !articles.length" class="spinner" />

      <template v-for="article in visibleArticles" :key="article.item">
        <SizeGrid
          v-if="expanded === article.item || visibleArticles.length === 1"
          :title="article.name"
          :subtitle="article.is_variant_parent ? 'Tippen auf die Größe = +1' : article.category_name"
          :rows="rowsFor(article)"
          :active-key="activeKey"
          :columns="article.is_variant_parent ? 2 : 1"
          :disabled="!isOpen"
          @inc="row => count(row, 1)"
          @dec="row => count(row, -1)"
        />
        <button v-else type="button" class="card collapsed" @click="expanded = article.item">
          <span>{{ article.name }}</span>
          <small :class="{ done: doneRows(article) === rowsFor(article).length }">{{ summary(article) }}</small>
          <i class="pi pi-chevron-down" aria-hidden="true"></i>
        </button>
      </template>

      <button v-if="isOpen" type="button" class="text-button" @click="pickerOpen = true">
        <i class="pi pi-plus" aria-hidden="true"></i> Etwas anderes liegt hier
      </button>
    </main>

    <footer v-if="isOpen" class="count-footer">
      <div class="count-footer__info">
        <small>Zuletzt</small>
        <strong>{{ activeRow ? `${activeRow.label} → ${activeRow.value ?? '–'}` : '–' }}</strong>
      </div>
      <button type="button" class="footer-button" :disabled="!activeRow" @click="padOpen = true">
        <span class="pad-chip">123</span> Menge eingeben
      </button>
    </footer>

    <NumberPadSheet
      :open="padOpen"
      :title="activeRow?.label ?? ''"
      :subtitle="activeArticleName"
      @close="padOpen = false"
      @set="quantity => setQuantity(quantity)"
      @add="quantity => addQuantity(quantity)"
    />
    <ArticlePicker :visible="pickerOpen" @close="pickerOpen = false" @pick="addArticle" />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import Message from 'primevue/message'
import ProgressSpinner from 'primevue/progressspinner'
import CountScreenHeader from '@/components/stocktaking/molecules/CountScreenHeader.vue'
import SizeGrid from '@/components/stocktaking/molecules/SizeGrid.vue'
import NumberPadSheet from '@/components/stocktaking/molecules/NumberPadSheet.vue'
import ArticlePicker from '@/components/stocktaking/organisms/ArticlePicker.vue'
import { useStocktakingStore } from '@/stores/stocktaking'
import { useAreaCountRows } from '@/composables/useAreaCountRows'
import type { CatalogArticle, SizeRow } from '@/types/stocktaking'

const route = useRoute()
const router = useRouter()
const store = useStocktakingStore()
const countId = computed(() => Number(route.params.id))
const areaId = computed(() => Number(route.params.areaId))
const area = computed(() => store.current?.areas.find(a => a.id === areaId.value) ?? null)
const isOpen = computed(() => store.current?.status === 'open')

const { articles, rowsFor, addArticle: addExtra, load: loadRows } = useAreaCountRows(area)
const expanded = ref<number | null>(null)
const activeKey = ref<string | null>(null)
const padOpen = ref(false)
const pickerOpen = ref(false)
const filter = ref('')

const visibleArticles = computed(() => {
  const term = filter.value.trim().toLowerCase()
  if (!term) return articles.value
  return articles.value.filter(a => `${a.name} ${a.category_name}`.toLowerCase().includes(term))
})

const allRows = computed(() => articles.value.flatMap(article => rowsFor(article).map(row => ({ row, article }))))
const activeRow = computed(() => allRows.value.find(entry => entry.row.key === activeKey.value)?.row ?? null)
const activeArticleName = computed(() => allRows.value.find(entry => entry.row.key === activeKey.value)?.article.name ?? '')

function doneRows(article: CatalogArticle) {
  return rowsFor(article).filter(row => row.value !== null).length
}

function summary(article: CatalogArticle) {
  const rows = rowsFor(article)
  if (!article.is_variant_parent) return rows[0]?.value !== null ? `${rows[0]?.value} gezählt` : 'offen'
  return `${doneRows(article)}/${rows.length} Größen`
}

function count(row: SizeRow, delta: number) {
  activeKey.value = row.key
  store.step({ location: row.location, item: row.item, item_variant: row.item_variant, delta })
}

function setQuantity(quantity: number) {
  const row = activeRow.value
  padOpen.value = false
  if (!row) return
  store.step({ location: row.location, item: row.item, item_variant: row.item_variant, quantity })
}

function addQuantity(quantity: number) {
  const row = activeRow.value
  padOpen.value = false
  if (!row) return
  store.step({ location: row.location, item: row.item, item_variant: row.item_variant, delta: quantity })
}

async function addArticle(article: CatalogArticle) {
  pickerOpen.value = false
  addExtra(article.item)
  expanded.value = article.item
}

async function finish() {
  if (!area.value) return
  if (await store.completeArea(area.value.id)) {
    await router.push({ name: 'stocktaking-finish-area', params: { id: countId.value, areaId: area.value.id } })
  }
}

async function load() {
  if (store.current?.id !== countId.value) await store.loadCount(countId.value)
  await loadRows()
  const firstOpen = articles.value.find(article => doneRows(article) < rowsFor(article).length)
  expanded.value = (firstOpen ?? articles.value[0])?.item ?? null
}

watch(expanded, () => {
  const article = articles.value.find(a => a.item === expanded.value)
  if (article && !rowsFor(article).some(row => row.key === activeKey.value)) activeKey.value = rowsFor(article)[0]?.key ?? null
})
onMounted(load)
</script>

<style scoped src="./count-screen.css"></style>
<style scoped>
.collapsed {
  font: inherit;
  color: var(--jf-color-text);
  display: flex;
  align-items: center;
  gap: var(--jf-space-1);
  padding: var(--jf-space-1-5);
  min-height: var(--jf-touch-target);
  text-align: left;
  cursor: pointer;
}
.collapsed span { flex: 1; font-weight: var(--jf-weight-semibold); }
.collapsed small { color: var(--jf-color-text-muted); }
.collapsed small.done { color: var(--jf-color-success); font-weight: var(--jf-weight-semibold); }
</style>
