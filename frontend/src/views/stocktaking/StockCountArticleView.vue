<template>
  <div class="count-page">
    <CountScreenHeader
      :title="article?.name ?? 'Artikel'"
      :kicker="`Nach Artikel${article?.category_name ? ` · ${article.category_name}` : ''}`"
      :back="{ name: 'stocktaking-overview', params: { id: countId }, query: { weg: 'artikel' } }"
      back-label="Zurück zur Artikelliste"
    >
      <template #actions>
        <button type="button" class="info-button" :aria-label="'Wie hängen Bestand und Lagerort zusammen?'" @click="hintVisible = !hintVisible">
          <i class="pi pi-info-circle" aria-hidden="true"></i>
        </button>
      </template>
    </CountScreenHeader>

    <main class="count-main">
      <Message v-if="store.error" severity="error" :closable="true" @close="store.error = null">{{ store.error }}</Message>
      <LocationHint
        :visible="hintVisible"
        :single="single"
        :location-name="areas[0]?.location_name"
        @dismiss="dismissHint"
      />

      <section v-if="!single" class="places" aria-label="Wo zählst du gerade?">
        <span class="places__label">Ich zähle gerade in</span>
        <div role="radiogroup" aria-label="Lagerort" class="places__chips">
          <button
            v-for="place in shownPlaces"
            :key="place.location"
            type="button"
            role="radio"
            :aria-checked="place.location === location"
            class="chip"
            :class="{ 'chip--on': place.location === location }"
            @click="location = place.location"
          >
            {{ place.location_name }}<span class="chip__count">{{ totalAt(place.location) }}</span>
          </button>
          <select v-model.number="otherPlace" class="chip chip--add" aria-label="Anderen Lagerort wählen" @change="addPlace">
            <option :value="0">+ Ort</option>
            <option v-for="place in hiddenPlaces" :key="place.location" :value="place.location">{{ placeName(place) }}</option>
          </select>
        </div>
      </section>
      <section v-else class="card single-place">
        <i class="pi pi-home" aria-hidden="true"></i>
        <span>Gezählt wird in <strong>{{ areas[0]?.location_name }}</strong></span>
      </section>

      <ProgressSpinner v-if="!article && store.loading" class="spinner" />
      <SizeGrid
        v-if="article"
        :rows="rows"
        :active-key="activeKey"
        :columns="1"
        :disabled="!isOpen || !location"
        @inc="row => count(row, 1)"
        @dec="row => count(row, -1)"
      />
    </main>

    <footer class="count-footer">
      <div class="count-footer__info">
        <small>{{ single ? 'Gezählt' : 'Gezählt an allen Orten' }}</small>
        <strong>{{ grandTotal }} Stück</strong>
      </div>
      <button v-if="isOpen" type="button" class="footer-button" :disabled="!activeRow" aria-label="Menge eingeben" @click="padOpen = true">
        <span class="pad-chip">123</span>
      </button>
      <button v-if="isOpen && !progress?.completed_at" type="button" class="footer-button footer-button--primary" :disabled="store.saving" @click="finish">
        Artikel fertig
      </button>
      <RouterLink v-else class="footer-button footer-button--primary" :to="{ name: 'stocktaking-finish-article', params: { id: countId, itemId } }">Abgleich</RouterLink>
    </footer>

    <NumberPadSheet
      :open="padOpen"
      :title="activeRow?.label ?? ''"
      :subtitle="`${article?.name ?? ''} · ${placeLabel}`"
      @close="padOpen = false"
      @set="quantity => setQuantity(quantity)"
      @add="quantity => addQuantity(quantity)"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import Message from 'primevue/message'
import ProgressSpinner from 'primevue/progressspinner'
import CountScreenHeader from '@/components/stocktaking/molecules/CountScreenHeader.vue'
import SizeGrid from '@/components/stocktaking/molecules/SizeGrid.vue'
import LocationHint from '@/components/stocktaking/molecules/LocationHint.vue'
import NumberPadSheet from '@/components/stocktaking/molecules/NumberPadSheet.vue'
import { positionKey, useStocktakingStore } from '@/stores/stocktaking'
import type { SizeRow, StockCountArea } from '@/types/stocktaking'

const HINT_KEY = 'jf-stocktaking-location-hint-seen'

const route = useRoute()
const router = useRouter()
const store = useStocktakingStore()
const countId = computed(() => Number(route.params.id))
const itemId = computed(() => Number(route.params.itemId))
const article = computed(() => store.catalog[itemId.value] ?? null)
const progress = computed(() => store.articles.find(a => a.item === itemId.value) ?? null)
const isOpen = computed(() => store.current?.status === 'open')
const areas = computed(() => store.current?.areas ?? [])
const single = computed(() => areas.value.length === 1)

const location = ref<number | null>(null)
const addedPlaces = ref<number[]>([])
const otherPlace = ref(0)
const activeKey = ref<string | null>(null)
const padOpen = ref(false)
const hintVisible = ref(localStorage.getItem(HINT_KEY) !== '1')

/** Places where the article is expected or was counted, plus the ones the helper added. */
const shownPlaces = computed<StockCountArea[]>(() => {
  const withStock = new Set(store.positions.map(p => p.location))
  return areas.value.filter(a => withStock.has(a.location) || addedPlaces.value.includes(a.location) || a.location === location.value)
})
const hiddenPlaces = computed(() => areas.value.filter(a => !shownPlaces.value.includes(a)))
const placeLabel = computed(() => areas.value.find(a => a.location === location.value)?.location_name ?? '')

function placeName(place: StockCountArea) {
  return place.parent_name ? `${place.parent_name} › ${place.location_name}` : place.location_name
}

function addPlace() {
  if (!otherPlace.value) return
  addedPlaces.value.push(otherPlace.value)
  location.value = otherPlace.value
  otherPlace.value = 0
}

function variants() {
  if (!article.value) return []
  return article.value.is_variant_parent ? article.value.variants : [null]
}

function keyAt(place: number, variantId: number | null) {
  return positionKey(place, article.value?.item ?? itemId.value, variantId)
}

function totalAt(place: number) {
  return variants().reduce((sum, variant) => sum + (store.countedFor(keyAt(place, variant?.id ?? null)) ?? 0), 0)
}

const grandTotal = computed(() => areas.value.reduce((sum, area) => sum + totalAt(area.location), 0))

const rows = computed<SizeRow[]>(() => {
  const here = location.value
  if (!here || !article.value) return []
  return variants().map(variant => {
    const elsewhere = shownPlaces.value
      .filter(place => place.location !== here)
      .map(place => ({ name: place.location_name, value: store.countedFor(keyAt(place.location, variant?.id ?? null)) }))
      .filter(entry => entry.value !== null)
      .map(entry => `${entry.name} ${entry.value}`)
    return {
      key: keyAt(here, variant?.id ?? null),
      label: variant ? variant.label : 'Menge',
      value: store.countedFor(keyAt(here, variant?.id ?? null)),
      hint: elsewhere.length ? `+ ${elsewhere.join(' · ')}` : '',
      location: here,
      item: variant ? null : itemId.value,
      item_variant: variant?.id ?? null,
    }
  })
})
const activeRow = computed(() => rows.value.find(row => row.key === activeKey.value) ?? rows.value[0] ?? null)

function count(row: SizeRow, delta: number) {
  activeKey.value = row.key
  store.step({ location: row.location, item: row.item, item_variant: row.item_variant, delta })
}

function setQuantity(quantity: number) {
  const row = activeRow.value
  padOpen.value = false
  if (row) store.step({ location: row.location, item: row.item, item_variant: row.item_variant, quantity })
}

function addQuantity(quantity: number) {
  const row = activeRow.value
  padOpen.value = false
  if (row) store.step({ location: row.location, item: row.item, item_variant: row.item_variant, delta: quantity })
}

function dismissHint() {
  hintVisible.value = false
  localStorage.setItem(HINT_KEY, '1')
}

async function finish() {
  if (await store.completeArticle(itemId.value)) {
    await router.push({ name: 'stocktaking-finish-article', params: { id: countId.value, itemId: itemId.value } })
  }
}

async function load() {
  if (store.current?.id !== countId.value) await store.loadCount(countId.value)
  await Promise.all([store.loadCatalog([itemId.value]), store.loadPositions({ item: itemId.value }), store.loadArticles()])
  if (single.value) location.value = areas.value[0]?.location ?? null
  else location.value = shownPlaces.value[0]?.location ?? areas.value[0]?.location ?? null
}

watch(location, () => { activeKey.value = null })
onMounted(load)
</script>

<style scoped src="./count-screen.css"></style>
<style scoped>
.info-button {
  width: var(--jf-touch-target);
  height: var(--jf-touch-target);
  border: 0;
  background: none;
  color: var(--jf-color-text);
  font-size: 1.2rem;
  cursor: pointer;
  border-radius: var(--jf-radius-md);
}
.info-button:focus-visible { outline: var(--jf-focus-ring); }
.places { display: flex; flex-direction: column; gap: var(--jf-space-1); }
.places__label { font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); color: var(--jf-color-text-muted); }
.places__chips { display: flex; gap: var(--jf-space-1); overflow-x: auto; padding-bottom: 2px; }
.chip {
  font: inherit;
  font-size: var(--jf-text-sm);
  font-weight: var(--jf-weight-semibold);
  min-height: var(--jf-touch-target);
  padding: 0 var(--jf-space-1-5);
  border-radius: 999px;
  border: 1px solid var(--jf-color-border);
  background: var(--jf-color-card);
  color: var(--jf-color-text);
  white-space: nowrap;
  display: inline-flex;
  align-items: center;
  gap: var(--jf-space-1);
  cursor: pointer;
}
.chip--on { border: 2px solid var(--jf-color-primary); background: var(--jf-color-selected); color: var(--jf-color-selected-text); }
.chip__count {
  font-size: var(--jf-text-xs);
  border-radius: 999px;
  padding: 1px 7px;
  background: var(--p-content-hover-background);
}
.chip--on .chip__count { background: var(--jf-color-primary); color: var(--jf-color-on-primary); }
.chip--add { border-style: dashed; padding-right: var(--jf-space-1); }
.chip:focus-visible { outline: var(--jf-focus-ring); }
.single-place { display: flex; align-items: center; gap: var(--jf-space-1); padding: var(--jf-space-1) var(--jf-space-1-5); font-size: var(--jf-text-sm); }
</style>
