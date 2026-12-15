<template>
  <div class="print-page">
    <div class="no-print toolbar">
      <RouterLink :to="{ name: 'stocktaking-overview', params: { id: countId } }">‹ Zurück zur Inventur</RouterLink>
      <div class="segmented" role="radiogroup" aria-label="Was drucken">
        <button type="button" role="radio" :aria-checked="kind === 'labels'" :class="{ active: kind === 'labels' }" @click="kind = 'labels'">Etiketten</button>
        <button type="button" role="radio" :aria-checked="kind === 'lists'" :class="{ active: kind === 'lists' }" @click="kind = 'lists'">Zähllisten</button>
      </div>
      <Button label="Drucken" icon="pi pi-print" @click="print" />
    </div>
    <Message v-if="store.error" severity="error" class="no-print" :closable="false">{{ store.error }}</Message>
    <p v-if="kind === 'labels'" class="no-print hint">
      Etikett ans Regal kleben: Wer es in der Inventur scannt, landet direkt beim Zählen dieses Lagerorts.
    </p>

    <section v-if="kind === 'labels'" class="labels">
      <figure v-for="label in store.labels" :key="label.location" class="label">
        <!-- eslint-disable-next-line vue/no-v-html -- SVG generated locally by the qrcode package -->
        <div class="label__qr" v-html="qr[label.location] ?? ''"></div>
        <figcaption>
          <strong>{{ label.name }}</strong>
          <span>{{ label.path }}</span>
        </figcaption>
      </figure>
    </section>

    <section v-else class="lists">
      <article v-for="area in store.current?.areas ?? []" :key="area.id" class="sheet">
        <header>
          <h2>{{ area.parent_name ? `${area.parent_name} › ` : '' }}{{ area.location_name }}</h2>
          <span>{{ store.current?.title }} · gezählt von: ____________________</span>
        </header>
        <table>
          <thead><tr><th>Artikel</th><th>Größe</th><th class="count">Gezählt</th></tr></thead>
          <tbody>
            <tr v-for="row in rowsFor(area.location)" :key="row.key">
              <td>{{ row.article }}</td><td>{{ row.size }}</td><td class="count"></td>
            </tr>
            <tr v-for="n in 4" :key="`blank-${n}`" class="blank"><td></td><td></td><td class="count"></td></tr>
          </tbody>
        </table>
      </article>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import QRCode from 'qrcode'
import Button from 'primevue/button'
import Message from 'primevue/message'
import { useStocktakingStore } from '@/stores/stocktaking'

const route = useRoute()
const store = useStocktakingStore()
const countId = computed(() => Number(route.params.id))
const kind = ref<'labels' | 'lists'>(route.query.art === 'listen' ? 'lists' : 'labels')
const qr = ref<Record<number, string>>({})

function rowsFor(location: number) {
  const itemIds = [...new Set(store.positions.filter(p => p.location === location).map(p => p.item))]
  return itemIds
    .map(id => store.catalog[id])
    .filter(Boolean)
    .sort((a, b) => a!.name.localeCompare(b!.name, 'de'))
    .flatMap(article => {
      if (!article!.is_variant_parent) return [{ key: `${location}-${article!.item}`, article: article!.name, size: '–' }]
      return article!.variants.map(variant => ({ key: `${location}-${variant.id}`, article: article!.name, size: variant.label }))
    })
}

async function renderCodes() {
  const entries = await Promise.all(
    store.labels.map(async label => [label.location, await QRCode.toString(label.code, { type: 'svg', margin: 1, errorCorrectionLevel: 'M' })] as const),
  )
  qr.value = Object.fromEntries(entries)
}

function print() {
  window.print()
}

watch(kind, async () => {
  if (kind.value === 'lists' && !store.positions.length) await loadLists()
})

async function loadLists() {
  await store.loadPositions({})
  await store.loadCatalog(store.positions.map(p => p.item))
}

onMounted(async () => {
  if (store.current?.id !== countId.value) await store.loadCount(countId.value)
  await store.loadLabels()
  await renderCodes()
  if (kind.value === 'lists') await loadLists()
})
</script>

<style scoped>
.print-page { display: flex; flex-direction: column; gap: var(--jf-space-2); }
.toolbar { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-2); }
.toolbar a { margin-right: auto; }
.segmented { display: inline-grid; grid-template-columns: repeat(2, auto); background: var(--p-content-hover-background); border-radius: var(--jf-radius-md); padding: 3px; }
.segmented button { font: inherit; border: 0; background: none; padding: 0 var(--jf-space-2); min-height: 2.25rem; border-radius: calc(var(--jf-radius-md) - 2px); cursor: pointer; color: inherit; }
.segmented .active { background: var(--jf-color-card); font-weight: var(--jf-weight-semibold); }
.hint { margin: 0; color: var(--jf-color-text-muted); }
.labels { display: grid; grid-template-columns: repeat(auto-fill, minmax(15rem, 1fr)); gap: var(--jf-space-2); }
.label {
  margin: 0;
  display: flex;
  align-items: center;
  gap: var(--jf-space-1-5);
  border: 1px dashed var(--p-surface-400);
  border-radius: var(--jf-radius-md);
  padding: var(--jf-space-1-5);
  background: var(--p-surface-0);
  color: var(--p-surface-950);
  break-inside: avoid;
}
.label__qr { width: 6rem; height: 6rem; flex-shrink: 0; }
.label__qr :deep(svg) { width: 100%; height: 100%; }
.label figcaption { display: flex; flex-direction: column; gap: 2px; }
.label figcaption strong { font-size: 1.2rem; }
.label figcaption span { font-size: 0.8rem; }
.sheet { background: var(--p-surface-0); color: var(--p-surface-950); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); padding: var(--jf-space-2); break-after: page; }
.sheet header { display: flex; flex-wrap: wrap; justify-content: space-between; gap: var(--jf-space-1); margin-bottom: var(--jf-space-1); }
.sheet h2 { margin: 0; font-size: 1.2rem; }
.sheet table { width: 100%; border-collapse: collapse; font-size: 0.95rem; }
.sheet th, .sheet td { border: 1px solid var(--p-surface-400); padding: 0.4rem 0.6rem; text-align: left; height: 1.9rem; }
.sheet .count { width: 7rem; }
.lists { display: flex; flex-direction: column; gap: var(--jf-space-2); }
@media print {
  .no-print { display: none !important; }
  .sheet { border: 0; padding: 0; }
  .label { border-color: var(--p-surface-400); }
}
</style>
