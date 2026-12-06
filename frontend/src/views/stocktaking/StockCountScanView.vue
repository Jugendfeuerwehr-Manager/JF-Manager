<template>
  <div class="count-page scan-page">
    <CountScreenHeader :title="'Scannen'" :kicker="placeName || 'Lagerort wählen'" :back="backRoute" back-label="Scan beenden">
      <template #actions>
        <button v-if="scanner.active.value" type="button" class="torch" :aria-pressed="torch" aria-label="Taschenlampe" @click="toggleTorch">
          <i class="pi pi-bolt" aria-hidden="true"></i>
        </button>
      </template>
    </CountScreenHeader>

    <main class="count-main">
      <Message v-if="store.error" severity="error" :closable="true" @close="store.error = null">{{ store.error }}</Message>

      <div class="viewfinder">
        <video ref="video" muted playsinline aria-label="Kamerabild"></video>
        <div v-if="scanner.active.value" class="viewfinder__frame" aria-hidden="true"></div>
        <div v-if="!scanner.active.value" class="viewfinder__idle">
          <template v-if="scanner.supported.value">
            <button type="button" class="footer-button footer-button--primary" @click="scanner.start()">
              <i class="pi pi-camera" aria-hidden="true"></i> Kamera starten
            </button>
          </template>
          <p v-else>Dieser Browser kann nicht mit der Kamera scannen. Tippe den Code ein oder nutze einen Handscanner.</p>
          <p v-if="scanner.error.value" class="viewfinder__error">{{ scanner.error.value }}</p>
        </div>
      </div>

      <form class="search" @submit.prevent="submitTyped">
        <label class="sr-only" for="scan-code">Code eingeben</label>
        <i class="pi pi-hashtag" aria-hidden="true"></i>
        <input id="scan-code" ref="typed" v-model="typedCode" type="text" inputmode="text" autocomplete="off" placeholder="Code eintippen oder Handscanner" />
        <button type="submit" class="small-button" :disabled="!typedCode.trim()">OK</button>
      </form>

      <div v-if="!single" class="places" role="radiogroup" aria-label="Lagerort">
        <button
          v-for="area in store.current?.areas ?? []"
          :key="area.id"
          type="button"
          role="radio"
          class="chip"
          :class="{ 'chip--on': area.location === location }"
          :aria-checked="area.location === location"
          @click="location = area.location"
        >{{ area.location_name }}</button>
      </div>

      <div class="segmented" role="radiogroup" aria-label="Was passiert beim Scan">
        <button type="button" role="radio" :aria-checked="mode === 'plus'" :class="{ active: mode === 'plus' }" @click="mode = 'plus'">Jeder Scan +1</button>
        <button type="button" role="radio" :aria-checked="mode === 'amount'" :class="{ active: mode === 'amount' }" @click="mode = 'amount'">Scan, dann Menge</button>
      </div>

      <div v-if="last" class="card last" role="status">
        <span class="last__icon" aria-hidden="true"><i class="pi pi-check"></i></span>
        <span class="last__text"><strong>{{ last.label }}</strong><small>{{ last.note }}</small></span>
        <span class="last__value">{{ store.countedFor(last.key) ?? '–' }}</span>
      </div>

      <div v-if="choosing" class="card choose">
        <strong>{{ choosing.name }}: welche Größe?</strong>
        <div class="choose__sizes">
          <button v-for="variant in choosing.variants" :key="variant.id" type="button" class="chip" @click="chooseSize(variant.id, variant.label)">{{ variant.label }}</button>
        </div>
      </div>

      <h2 v-if="recent.length" class="group-title">Zuletzt gescannt</h2>
      <ul class="recent">
        <li v-for="entry in recent" :key="entry.id" :class="{ unknown: !entry.key }">
          <span>{{ entry.label }}</span>
          <template v-if="entry.key">
            <span class="recent__count">{{ store.countedFor(entry.key) ?? '–' }}</span>
            <button type="button" class="small-button" :aria-label="`${entry.label}: eins zurücknehmen`" @click="undo(entry)">−1</button>
          </template>
          <small v-else>unbekannter Code</small>
        </li>
      </ul>
    </main>

    <footer class="count-footer">
      <RouterLink class="footer-button footer-button--primary wide" :to="backRoute">Zur Zählliste</RouterLink>
    </footer>

    <NumberPadSheet :open="padTarget !== null" :title="padTarget?.label ?? ''" subtitle="Menge setzen" @close="padTarget = null" @set="q => applyPad(q, 'set')" @add="q => applyPad(q, 'add')" />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRoute, useRouter, type RouteLocationRaw } from 'vue-router'
import Message from 'primevue/message'
import CountScreenHeader from '@/components/stocktaking/molecules/CountScreenHeader.vue'
import NumberPadSheet from '@/components/stocktaking/molecules/NumberPadSheet.vue'
import { useBarcodeScanner } from '@/composables/useBarcodeScanner'
import { positionKey, useStocktakingStore } from '@/stores/stocktaking'
import type { CatalogArticle } from '@/types/stocktaking'

interface Target { key: string; label: string; item: number | null; item_variant: number | null; location: number }
interface RecentEntry { id: number; label: string; key: string | null; target: Target | null }

const route = useRoute()
const router = useRouter()
const store = useStocktakingStore()
const countId = computed(() => Number(route.params.id))
const video = ref<HTMLVideoElement | null>(null)
const typed = ref<HTMLInputElement | null>(null)
const typedCode = ref('')
const mode = ref<'plus' | 'amount'>('plus')
const location = ref<number | null>(null)
const recent = ref<RecentEntry[]>([])
const last = ref<{ key: string; label: string; note: string } | null>(null)
const choosing = ref<CatalogArticle | null>(null)
const padTarget = ref<Target | null>(null)
const torch = ref(false)
let nextId = 1

const single = computed(() => (store.current?.areas.length ?? 0) === 1)
const placeName = computed(() => store.current?.areas.find(a => a.location === location.value)?.location_name ?? '')
const areaFromQuery = computed(() => (route.query.ort ? Number(route.query.ort) : null))
const backRoute = computed<RouteLocationRaw>(() =>
  areaFromQuery.value
    ? { name: 'stocktaking-area', params: { id: countId.value, areaId: areaFromQuery.value } }
    : { name: 'stocktaking-overview', params: { id: countId.value } },
)

const scanner = useBarcodeScanner(video, code => void handle(code))

async function toggleTorch() {
  torch.value = !torch.value
  await scanner.setTorch(torch.value)
}

function submitTyped() {
  const code = typedCode.value.trim()
  typedCode.value = ''
  if (code) void handle(code)
  typed.value?.focus()
}

function remember(label: string, target: Target | null) {
  recent.value = [{ id: nextId++, label, key: target?.key ?? null, target }, ...recent.value].slice(0, 8)
}

function count(target: Target) {
  if (mode.value === 'amount') {
    padTarget.value = target
    return
  }
  store.step({ location: target.location, item: target.item, item_variant: target.item_variant, delta: 1 })
  last.value = { key: target.key, label: target.label, note: `+1 in ${placeName.value}` }
  remember(target.label, target)
}

function applyPad(quantity: number, kind: 'set' | 'add') {
  const target = padTarget.value
  padTarget.value = null
  if (!target) return
  store.step({ location: target.location, item: target.item, item_variant: target.item_variant, ...(kind === 'set' ? { quantity } : { delta: quantity }) })
  last.value = { key: target.key, label: target.label, note: kind === 'set' ? `auf ${quantity} gesetzt` : `+${quantity}` }
  remember(target.label, target)
}

function targetFor(item: number, variant: number | null, label: string): Target | null {
  if (!location.value) {
    store.error = 'Bitte zuerst den Lagerort wählen, in dem du scannst.'
    return null
  }
  return { key: positionKey(location.value, item, variant), label, item: variant ? null : item, item_variant: variant, location: location.value }
}

function chooseSize(variantId: number, label: string) {
  const article = choosing.value
  choosing.value = null
  if (!article) return
  const target = targetFor(article.item, variantId, `${article.name} · ${label}`)
  if (target) count(target)
}

async function handle(code: string) {
  const found = await store.lookup(code)
  if (!found) return
  if (found.location) {
    if (!areaFromQuery.value && !route.query.bleiben) {
      await router.push({ name: 'stocktaking-area', params: { id: countId.value, areaId: found.location.area } })
      return
    }
    location.value = found.location.location
    last.value = null
    remember(`Lagerort: ${found.location.name}`, null)
    return
  }
  const hit = found.results[0]
  if (!hit) {
    remember(code, null)
    return
  }
  if (hit.is_variant_parent) {
    await store.loadCatalog([hit.item])
    choosing.value = store.catalog[hit.item] ?? null
    return
  }
  const target = targetFor(hit.item, hit.item_variant, hit.label)
  if (target) count(target)
}

function undo(entry: RecentEntry) {
  if (!entry.target) return
  store.step({ location: entry.target.location, item: entry.target.item, item_variant: entry.target.item_variant, delta: -1 })
}

onMounted(async () => {
  if (store.current?.id !== countId.value) await store.loadCount(countId.value)
  const areas = store.current?.areas ?? []
  location.value = areas.find(a => a.id === areaFromQuery.value)?.location ?? (areas.length === 1 ? areas[0]!.location : null)
  if (scanner.supported.value) void scanner.start()
  else typed.value?.focus()
})
</script>

<style scoped src="./count-screen.css"></style>
<style scoped>
.viewfinder {
  position: relative;
  aspect-ratio: 4 / 3;
  background: var(--p-surface-900);
  border-radius: var(--jf-radius-lg);
  overflow: hidden;
}
.viewfinder video { width: 100%; height: 100%; object-fit: cover; display: block; }
.viewfinder__frame {
  position: absolute;
  inset: 28% 14%;
  border: 3px solid var(--p-surface-0);
  border-radius: var(--jf-radius-lg);
  box-shadow: 0 0 0 999px color-mix(in srgb, var(--p-surface-950) 25%, transparent);
}
.viewfinder__idle {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: var(--jf-space-1);
  padding: var(--jf-space-2);
  color: var(--p-surface-100);
  text-align: center;
}
.viewfinder__idle p { margin: 0; font-size: var(--jf-text-sm); }
.viewfinder__error { color: var(--p-amber-200); }
.torch { width: var(--jf-touch-target); height: var(--jf-touch-target); border: 0; border-radius: 999px; background: var(--p-content-hover-background); color: var(--jf-color-text); cursor: pointer; }
.torch[aria-pressed='true'] { background: var(--p-amber-200); }
.places { display: flex; gap: var(--jf-space-1); overflow-x: auto; }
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
  cursor: pointer;
}
.chip--on { border: 2px solid var(--jf-color-primary); background: var(--jf-color-selected); }
.last {
  display: flex;
  align-items: center;
  gap: var(--jf-space-1-5);
  padding: var(--jf-space-1-5);
  background: var(--jf-color-success-surface);
  border-color: color-mix(in srgb, var(--jf-color-success) 40%, transparent);
}
.last__icon { width: 2.4rem; height: 2.4rem; border-radius: 999px; background: var(--jf-color-success); color: var(--jf-color-card); display: flex; align-items: center; justify-content: center; }
.last__text { flex: 1; display: flex; flex-direction: column; }
.last__text small { color: var(--jf-color-success); }
.last__value { font-size: var(--jf-text-2xl); font-weight: 800; font-variant-numeric: tabular-nums; }
.choose { padding: var(--jf-space-1-5); display: flex; flex-direction: column; gap: var(--jf-space-1); }
.choose__sizes { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.recent { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: var(--jf-space-0-5); }
.recent li {
  display: flex;
  align-items: center;
  gap: var(--jf-space-1);
  background: var(--jf-color-card);
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-md);
  padding: var(--jf-space-0-5) var(--jf-space-1) var(--jf-space-0-5) var(--jf-space-1-5);
  min-height: var(--jf-touch-target);
}
.recent li span:first-child { flex: 1; }
.recent li.unknown { background: var(--jf-color-warning-surface); color: var(--jf-color-warning); }
.recent__count { font-variant-numeric: tabular-nums; color: var(--jf-color-text-muted); }
.wide { flex: 1; justify-content: center; }
</style>
