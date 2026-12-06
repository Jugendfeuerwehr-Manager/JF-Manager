<template>
  <div class="count-page" :class="{ 'count-page--desk': isDesk }">
    <CountScreenHeader
      :title="count?.title ?? 'Inventur'"
      :kicker="count?.department_name ? `Inventur · ${count.department_name}` : 'Inventur'"
      :back="{ name: 'stocktaking-list' }"
      back-label="Zur Liste der Inventuren"
    >
      <template #actions>
        <span v-if="count?.blind && count.status === 'open'" class="badge badge--blind">Blindzählung</span>
        <span v-else-if="count && count.status !== 'open'" class="badge">{{ count.status === 'booked' ? 'Gebucht' : 'Abgebrochen' }}</span>
      </template>
    </CountScreenHeader>

    <main v-if="count" class="count-main">
      <Message v-if="store.error" severity="error" :closable="false">{{ store.error }}</Message>

      <section class="card progress">
        <svg width="76" height="76" viewBox="0 0 76 76" role="img" :aria-label="`${percent} Prozent gezählt`">
          <circle cx="38" cy="38" r="32" fill="none" class="progress__track" stroke-width="10" />
          <circle
            cx="38" cy="38" r="32" fill="none" class="progress__bar" stroke-width="10" stroke-linecap="round"
            :stroke-dasharray="`${(percent / 100) * 201} 201`" transform="rotate(-90 38 38)"
          />
          <text x="38" y="44" text-anchor="middle" class="progress__text">{{ percent }}%</text>
        </svg>
        <div class="progress__text-block">
          <strong>{{ count.summary.counted }} von {{ count.summary.positions }} Positionen</strong>
          <span>{{ count.summary.deviations }} Abweichungen · {{ count.summary.recount }} zum Nachzählen</span>
        </div>
      </section>

      <nav class="segmented" aria-label="Zählweise">
        <RouterLink :to="{ query: {} }" :aria-current="mode === 'ort' ? 'page' : undefined" :class="{ active: mode === 'ort' }">Nach Ort</RouterLink>
        <RouterLink :to="{ query: { weg: 'artikel' } }" :aria-current="mode === 'artikel' ? 'page' : undefined" :class="{ active: mode === 'artikel' }">Nach Artikel</RouterLink>
      </nav>

      <template v-if="mode === 'ort'">
        <RouterLink v-if="isDesk && count.status === 'open'" class="cta" :to="{ name: 'stocktaking-desk', params: { id: count.id } }">
          <span class="cta__text">
            <small>Am PC zählen</small>
            <strong>Zählplatz öffnen</strong>
            <small>Artikel suchen oder Barcode scannen, Menge per Tastatur</small>
          </span>
          <i class="pi pi-chevron-right" aria-hidden="true"></i>
        </RouterLink>
        <RouterLink v-else-if="nextArea && count.status === 'open'" class="cta" :to="{ name: 'stocktaking-area', params: { id: count.id, areaId: nextArea.id } }">
          <span class="cta__text">
            <small>{{ nextArea.counted ? 'Weiter zählen' : 'Als Nächstes zählen' }}</small>
            <strong>{{ areaName(nextArea) }}</strong>
            <small>{{ nextArea.positions - nextArea.counted }} Positionen offen</small>
          </span>
          <i class="pi pi-chevron-right" aria-hidden="true"></i>
        </RouterLink>

        <RouterLink v-if="count.status === 'open'" class="secondary-link" :to="{ name: 'stocktaking-scan', params: { id: count.id } }">
          <i class="pi pi-qrcode" aria-hidden="true"></i>
          <span>Etikett oder Artikel scannen</span>
          <small>springt direkt zum Lagerort</small>
        </RouterLink>

        <div class="section-head">
          <h2>Lagerorte</h2>
          <span>{{ count.areas.length }}</span>
        </div>
        <ul class="card list">
          <li v-for="area in count.areas" :key="area.id" :class="{ mine: area.assigned_to === myId && !area.completed_at }">
            <RouterLink class="list__main" :to="{ name: 'stocktaking-area', params: { id: count.id, areaId: area.id } }">
              <span class="avatar" :class="avatarClass(area)" aria-hidden="true">
                <i v-if="area.completed_at" class="pi pi-check"></i>
                <template v-else-if="area.assigned_to_name">{{ area.assigned_to === myId ? 'Du' : initials(area.assigned_to_name) }}</template>
              </span>
              <span class="list__text">
                <strong>{{ areaName(area) }}</strong>
                <small>{{ areaStatus(area) }}</small>
              </span>
            </RouterLink>
            <button
              v-if="count.status === 'open' && !area.completed_at && !area.assigned_to"
              type="button" class="small-button" @click="store.assignArea(area.id, true)"
            >Übernehmen</button>
            <button
              v-else-if="count.status === 'open' && !area.completed_at && area.assigned_to === myId"
              type="button" class="small-button small-button--quiet" @click="store.assignArea(area.id, false)"
            >Abgeben</button>
          </li>
        </ul>
      </template>

      <template v-else>
        <p class="muted">Gezählt wird nur, was im Lager liegt. Kleidung, die an Mitglieder ausgegeben ist, zählt nicht mit.</p>
        <label class="search">
          <span class="sr-only">Artikel suchen</span>
          <i class="pi pi-search" aria-hidden="true"></i>
          <input v-model="search" type="search" placeholder="Artikel suchen" />
          <RouterLink class="search__scan" :to="{ name: 'stocktaking-scan', params: { id: count.id } }" aria-label="Artikel scannen">
            <i class="pi pi-qrcode" aria-hidden="true"></i>
          </RouterLink>
        </label>
        <template v-for="group in articleGroups" :key="group.name">
          <h2 class="group-title">{{ group.name || 'Ohne Kategorie' }}</h2>
          <ul class="card list">
            <li v-for="article in group.items" :key="article.item" :class="{ mine: article.assigned_to === myId && !article.completed_at }">
              <RouterLink class="list__main" :to="{ name: 'stocktaking-article', params: { id: count.id, itemId: article.item } }">
                <span class="avatar" :class="articleAvatarClass(article)" aria-hidden="true">
                  <i v-if="article.completed_at" class="pi pi-check"></i>
                  <template v-else-if="article.assigned_to_name">{{ article.assigned_to === myId ? 'Du' : initials(article.assigned_to_name) }}</template>
                </span>
                <span class="list__text">
                  <strong>{{ article.name }}</strong>
                  <small>{{ articleStatus(article) }}</small>
                </span>
              </RouterLink>
              <button
                v-if="count.status === 'open' && !article.completed_at && !article.assigned_to"
                type="button" class="small-button" @click="store.assignArticle(article.item, true)"
              >Übernehmen</button>
            </li>
          </ul>
        </template>
      </template>

      <section v-if="count.can_book || count.can_delete" class="card lead">
        <h2>Leitung</h2>
        <RouterLink v-if="count.can_book" :to="{ name: 'stocktaking-review', params: { id: count.id } }"><i class="pi pi-check-square" aria-hidden="true"></i> Prüfen &amp; buchen</RouterLink>
        <RouterLink v-if="count.can_book" :to="{ name: 'stocktaking-print', params: { id: count.id } }"><i class="pi pi-print" aria-hidden="true"></i> Etiketten &amp; Zähllisten drucken</RouterLink>
        <button v-if="count.can_delete" type="button" class="lead__danger" @click="confirmDelete">
          <i class="pi pi-trash" aria-hidden="true"></i> Inventur löschen
        </button>
      </section>
    </main>
    <ProgressSpinner v-else-if="store.loading" class="spinner" />
    <Message v-else-if="store.error" severity="error" :closable="false" class="count-main">{{ store.error }}</Message>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import Message from 'primevue/message'
import ProgressSpinner from 'primevue/progressspinner'
import { useConfirm } from 'primevue/useconfirm'
import CountScreenHeader from '@/components/stocktaking/molecules/CountScreenHeader.vue'
import { useDeskSetup } from '@/composables/useDeskSetup'
import { useStocktakingStore } from '@/stores/stocktaking'
import { useAuthStore } from '@/stores/auth'
import type { StockCountArea, StockCountArticle } from '@/types/stocktaking'

const route = useRoute()
const router = useRouter()
const confirm = useConfirm()
const { isDesk } = useDeskSetup()
const store = useStocktakingStore()
const auth = useAuthStore()
const countId = computed(() => Number(route.params.id))
const count = computed(() => (store.current?.id === countId.value ? store.current : null))
const mode = computed(() => (route.query.weg === 'artikel' ? 'artikel' : 'ort'))
const myId = computed(() => auth.user?.id ?? null)
const search = ref('')

const percent = computed(() => {
  if (!count.value?.summary.positions) return 0
  return Math.round((count.value.summary.counted / count.value.summary.positions) * 100)
})

const nextArea = computed(() => {
  const open = count.value?.areas.filter(area => !area.completed_at) ?? []
  return open.find(area => area.assigned_to === myId.value) ?? open.find(area => !area.assigned_to) ?? null
})

const articleGroups = computed(() => {
  const term = search.value.trim().toLowerCase()
  const groups = new Map<string, StockCountArticle[]>()
  for (const article of store.articles) {
    if (term && !`${article.name} ${article.category_name}`.toLowerCase().includes(term)) continue
    if (!groups.has(article.category_name)) groups.set(article.category_name, [])
    groups.get(article.category_name)!.push(article)
  }
  return [...groups.entries()].map(([name, items]) => ({ name, items }))
})

function areaName(area: StockCountArea) {
  return area.parent_name ? `${area.parent_name} › ${area.location_name}` : area.location_name
}

function initials(name: string) {
  return name.split(/\s+/).map(part => part[0]).join('').slice(0, 2).toUpperCase()
}

function areaStatus(area: StockCountArea) {
  if (area.completed_at) return `${area.counted}/${area.positions} · ${area.deviations} Abweichungen`
  if (area.activity?.active && area.activity.by) return `${area.counted}/${area.positions} · ${area.activity.by} zählt gerade`
  if (area.assigned_to_name) return `${area.counted}/${area.positions} · ${area.assigned_to === myId.value ? 'dir zugeteilt' : area.assigned_to_name}`
  return `${area.counted}/${area.positions} · frei`
}

function articleStatus(article: StockCountArticle) {
  const sizes = article.is_variant_parent ? `${article.sizes_counted}/${article.sizes} Größen` : article.sizes_counted ? 'gezählt' : 'offen'
  if (article.completed_at) return `${sizes} · fertig`
  if (article.activity?.active && article.activity.by) return `${sizes} · ${article.activity.by} zählt gerade`
  const places = article.locations === 1 ? '1 Ort' : `${article.locations} Orte`
  return `${sizes} · ${places}`
}

function avatarClass(area: StockCountArea) {
  if (area.completed_at) return 'avatar--done'
  if (area.assigned_to === myId.value) return 'avatar--me'
  if (area.assigned_to) return 'avatar--other'
  return 'avatar--free'
}

function articleAvatarClass(article: StockCountArticle) {
  if (article.completed_at) return 'avatar--done'
  if (article.assigned_to === myId.value) return 'avatar--me'
  if (article.assigned_to) return 'avatar--other'
  return 'avatar--free'
}

function confirmDelete() {
  const current = count.value
  if (!current) return
  confirm.require({
    header: 'Inventur löschen?',
    message: `„${current.title}“ wird mit allen bisherigen Zählungen gelöscht. Der Bestand ändert sich dadurch nicht.`,
    icon: 'pi pi-exclamation-triangle',
    acceptLabel: 'Löschen',
    rejectLabel: 'Abbrechen',
    acceptClass: 'p-button-danger',
    accept: async () => {
      if (await store.deleteCount(current.id)) await router.push({ name: 'stocktaking-list' })
    },
  })
}

async function refresh(quiet = false) {
  await store.loadCount(countId.value, { quiet })
  if (mode.value === 'artikel') await store.loadArticles()
}

let timer: ReturnType<typeof setInterval> | undefined
onMounted(() => {
  void refresh()
  timer = setInterval(() => void refresh(true), 15000)
})
onBeforeUnmount(() => clearInterval(timer))
watch(mode, () => { if (mode.value === 'artikel') void store.loadArticles() })
</script>

<style scoped src="./count-screen.css"></style>
