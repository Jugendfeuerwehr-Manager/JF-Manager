<template>
  <div class="count-page">
    <CountScreenHeader :title="`${subject} abschließen`" :kicker="kicker" :back="backRoute" back-label="Zurück zum Zählen" />

    <main class="count-main">
      <Message v-if="store.error" severity="error" :closable="true" @close="store.error = null">{{ store.error }}</Message>

      <section class="tiles">
        <div class="card tile"><strong>{{ store.positions.length }}</strong><span>Positionen</span></div>
        <div class="card tile tile--ok"><strong>{{ matching }}</strong><span>stimmen</span></div>
        <div class="card tile tile--warn"><strong>{{ deviations.length }}</strong><span>weichen ab</span></div>
      </section>

      <p v-if="deviations.length" class="muted">
        Jetzt wird das Soll aufgedeckt. Zähl Abweichungen bitte gleich noch einmal nach, solange du noch davorstehst.
      </p>
      <Message v-else-if="!store.loading" severity="success" :closable="false">Alles stimmt mit dem Soll überein.</Message>

      <article v-for="row in deviations" :key="row.key" class="card deviation">
        <div class="deviation__head">
          <div class="deviation__text">
            <strong>{{ title(row) }}</strong>
            <small>gezählt {{ row.counted }} · Soll {{ row.expected }}</small>
          </div>
          <span class="deviation__delta" :class="(row.difference ?? 0) < 0 ? 'minus' : 'plus'">{{ signed(row.difference) }}</span>
        </div>
        <p v-for="hint in row.suggestions" :key="hint.text" class="deviation__hint">
          <i class="pi pi-info-circle" aria-hidden="true"></i>{{ hint.text }}
        </p>
        <div v-if="row.review_status === 'open'" class="deviation__actions">
          <button type="button" class="footer-button deviation__recount" :disabled="store.saving || !isOpen" @click="recount(row)">Nachzählen</button>
          <button type="button" class="footer-button" :disabled="store.saving || !isOpen" @click="store.setReviewStatus(row, 'confirmed')">Stimmt so</button>
        </div>
        <span v-else class="badge">{{ row.review_status === 'confirmed' ? `bestätigt ${signed(row.difference)}` : 'zum Nachzählen markiert' }}</span>
      </article>
    </main>

    <footer class="count-footer count-footer--stack">
      <RouterLink class="footer-button footer-button--primary footer-button--wide" :to="nextRoute">{{ nextLabel }}</RouterLink>
      <small>Noch wird nichts gebucht. Das passiert erst nach der Prüfung.</small>
    </footer>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { RouterLink, useRoute, useRouter, type RouteLocationRaw } from 'vue-router'
import Message from 'primevue/message'
import CountScreenHeader from '@/components/stocktaking/molecules/CountScreenHeader.vue'
import { useStocktakingStore } from '@/stores/stocktaking'
import type { StockCountPosition } from '@/types/stocktaking'

const route = useRoute()
const router = useRouter()
const store = useStocktakingStore()
const countId = computed(() => Number(route.params.id))
const areaId = computed(() => (route.params.areaId ? Number(route.params.areaId) : null))
const itemId = computed(() => (route.params.itemId ? Number(route.params.itemId) : null))
const byArticle = computed(() => itemId.value !== null)
const isOpen = computed(() => store.current?.status === 'open')
const area = computed(() => store.current?.areas.find(a => a.id === areaId.value) ?? null)
const subject = computed(() => (byArticle.value ? 'Artikel' : 'Lagerort'))

const kicker = computed(() => {
  if (byArticle.value) return `Nach Artikel · ${store.catalog[itemId.value!]?.name ?? ''}`
  return `Nach Ort · ${area.value?.parent_name ? `${area.value.parent_name} › ` : ''}${area.value?.location_name ?? ''}`
})

const backRoute = computed<RouteLocationRaw>(() =>
  byArticle.value
    ? { name: 'stocktaking-article', params: { id: countId.value, itemId: itemId.value } }
    : { name: 'stocktaking-area', params: { id: countId.value, areaId: areaId.value } },
)

const deviations = computed(() => store.positions.filter(p => p.difference))
const matching = computed(() => store.positions.filter(p => p.difference === 0).length)

const nextTarget = computed(() => {
  if (byArticle.value) {
    const next = store.articles.find(a => !a.completed_at && a.item !== itemId.value && (!a.assigned_to || a.assigned_to_name))
    return next ? { label: next.name, route: { name: 'stocktaking-article', params: { id: countId.value, itemId: next.item } } } : null
  }
  const next = store.current?.areas.find(a => !a.completed_at && a.id !== areaId.value && !a.assigned_to)
  return next ? { label: next.location_name, route: { name: 'stocktaking-area', params: { id: countId.value, areaId: next.id } } } : null
})

const nextRoute = computed<RouteLocationRaw>(
  () => nextTarget.value?.route ?? { name: 'stocktaking-overview', params: { id: countId.value }, query: byArticle.value ? { weg: 'artikel' } : {} },
)
const nextLabel = computed(() => (nextTarget.value ? `Weiter mit ${nextTarget.value.label}` : 'Zur Übersicht'))

function title(row: StockCountPosition) {
  if (byArticle.value) return `${row.variant_label || 'Menge'} · ${row.location_name}`
  return row.variant_label ? `${row.item_name} · ${row.variant_label}` : row.item_name
}

function signed(value: number | null) {
  if (value === null) return ''
  return value > 0 ? `+${value}` : `${value}`.replace('-', '−')
}

async function recount(row: StockCountPosition) {
  if (await store.setReviewStatus(row, 'recount')) await router.push(backRoute.value)
}

onMounted(async () => {
  if (store.current?.id !== countId.value) await store.loadCount(countId.value)
  else await store.loadCount(countId.value, { quiet: true })
  if (byArticle.value) {
    await Promise.all([store.loadPositions({ item: itemId.value! }), store.loadCatalog([itemId.value!]), store.loadArticles()])
  } else if (area.value) {
    await store.loadPositions({ location: area.value.location })
  }
})
</script>

<style scoped src="./count-screen.css"></style>
<style scoped>
.tiles { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--jf-space-1); }
.tile { padding: var(--jf-space-1) var(--jf-space-1-5); display: flex; flex-direction: column; gap: 2px; }
.tile strong { font-size: var(--jf-text-2xl); }
.tile span { font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
.tile--ok { background: var(--jf-color-success-surface); border-color: color-mix(in srgb, var(--jf-color-success) 40%, transparent); }
.tile--ok strong { color: var(--jf-color-success); }
.tile--warn { background: var(--jf-color-warning-surface); border-color: color-mix(in srgb, var(--jf-color-warning) 40%, transparent); }
.tile--warn strong { color: var(--jf-color-warning); }
.deviation { padding: var(--jf-space-1-5); display: flex; flex-direction: column; gap: var(--jf-space-1); }
.deviation__head { display: flex; align-items: center; gap: var(--jf-space-1); }
.deviation__text { flex: 1; display: flex; flex-direction: column; }
.deviation__text small { color: var(--jf-color-text-muted); }
.deviation__delta { font-size: var(--jf-text-xl); font-weight: 800; font-variant-numeric: tabular-nums; }
.deviation__delta.minus { color: var(--jf-color-danger); }
.deviation__delta.plus { color: var(--p-blue-700); }
.deviation__hint {
  margin: 0;
  background: var(--jf-color-info-surface);
  color: var(--jf-color-info);
  border-radius: var(--jf-radius-md);
  padding: var(--jf-space-1) var(--jf-space-1-5);
  font-size: var(--jf-text-sm);
  display: flex;
  gap: var(--jf-space-1);
}
.deviation__actions { display: flex; gap: var(--jf-space-1); }
.deviation__actions .footer-button { flex: 1; justify-content: center; min-height: var(--jf-touch-target); }
.deviation__recount { color: var(--jf-color-primary); border-color: var(--jf-color-primary); }
.badge { align-self: flex-start; }
.count-footer--stack { flex-direction: column; align-items: stretch; gap: var(--jf-space-1); }
.count-footer--stack small { text-align: center; font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
.footer-button--wide { justify-content: center; }
</style>
