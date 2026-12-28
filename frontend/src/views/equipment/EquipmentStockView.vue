<template>
  <div class="stock" :class="{ 'stock--detail': wide && detailId }">
    <aside class="filters" aria-label="Bestand durchsuchen">
      <button
        v-if="narrow"
        type="button"
        class="fold"
        :aria-expanded="panelOpen"
        aria-controls="stock-browse-panel"
        @click="panelOpen = !panelOpen"
      >
        <i :class="browse === 'tree' ? 'pi pi-sitemap' : 'pi pi-filter'" aria-hidden="true"></i>
        <span class="fold__text">
          <span class="fold__title">{{ browse === 'tree' ? 'Baum' : 'Filter' }}</span>
          <span class="fold__current">{{ panelSummary }}</span>
        </span>
        <i :class="panelOpen ? 'pi pi-chevron-up' : 'pi pi-chevron-down'" aria-hidden="true"></i>
      </button>
      <div v-show="!narrow || panelOpen" id="stock-browse-panel" class="filters__panel">
      <div class="browse" role="tablist" aria-label="Ansicht">
        <button type="button" role="tab" class="browse__tab" :class="{ 'is-on': browse === 'tree' }" :aria-selected="browse === 'tree'" @click="setBrowse('tree')"><i class="pi pi-sitemap" aria-hidden="true"></i> Baum</button>
        <button type="button" role="tab" class="browse__tab" :class="{ 'is-on': browse === 'filter' }" :aria-selected="browse === 'filter'" @click="setBrowse('filter')"><i class="pi pi-filter" aria-hidden="true"></i> Filter</button>
      </div>
      <label class="search">
        <i class="pi pi-search" aria-hidden="true"></i>
        <input v-model="searchText" type="search" placeholder="Nr., Barcode, Name, Person, Fahrzeug" aria-label="Bestand durchsuchen" />
      </label>
      <div v-if="special" class="special">
        <span>{{ special.label }}</span>
        <button type="button" class="text-link" @click="clearSpecial">entfernen</button>
      </div>
      <StockTree v-if="browse === 'tree'" :selected="treeKey" :reload-key="treeReload" @select="pickNode" />
      <fieldset v-for="facet in browse === 'filter' ? facetBlocks : []" :key="facet.key" class="facet">
        <legend>{{ facet.title }}</legend>
        <label v-for="option in facet.options" :key="option.value" class="facet__option">
          <Checkbox v-model="selected[facet.key]" :value="option.value" :input-id="`f-${facet.key}-${option.value}`" />
          <span class="facet__label">{{ option.label }}</span>
          <span class="facet__count">{{ option.count.toLocaleString('de-DE') }}</span>
        </label>
      </fieldset>
      <button v-if="hasFilters" type="button" class="text-link" @click="resetFilters">Alle Filter zurücksetzen</button>
      </div>
    </aside>

    <section class="list" aria-label="Stücke" :aria-busy="loading">
      <div v-if="picked.length" class="bulkbar" role="toolbar" aria-label="Aktionen für die Auswahl">
        <span class="bulkbar__count">{{ picked.length === 1 ? '1 Stück' : `${picked.length} Stücke` }} ausgewählt</span>
        <Button v-if="canChange" label="Verladen …" icon="pi pi-truck" size="small" severity="contrast" outlined @click="loadOpen = true" />
        <Button v-if="canChange" label="Einlagern …" icon="pi pi-warehouse" size="small" severity="contrast" outlined @click="storeOpen = true" />
        <Button v-if="canChange && picked.length > 1" label="Set bilden …" icon="pi pi-link" size="small" severity="contrast" outlined @click="setName = ''; setBarcode = ''; setOpen = true" />
        <Button v-if="canChange && canMasterData" label="Artikel …" icon="pi pi-tag" size="small" severity="contrast" outlined @click="articleOpen = true" />
        <Button v-if="canChange" label="Status …" size="small" severity="contrast" outlined @click="statusOpen = true" />
        <Button v-if="canInspect" label="Prüfung erfassen" icon="pi pi-check-square" size="small" severity="contrast" outlined @click="openBulkInspect" />
        <RouterLink :to="{ name: 'equipment-labels', query: { ids: picked.join(',') } }" class="p-button p-button-outlined p-button-contrast p-button-sm label-link"><i class="pi pi-qrcode" aria-hidden="true"></i> Etiketten</RouterLink>
        <Button v-if="canChange" label="Rückruf …" icon="pi pi-megaphone" size="small" severity="contrast" outlined @click="recallTitle = ''; recallOpen = true" />
        <Button v-if="canChange" label="Aussondern …" size="small" severity="danger" outlined @click="retireOpen = true" />
        <Button label="Auswahl aufheben" size="small" text severity="secondary" class="bulkbar__clear" @click="picked = []" />
      </div>

      <section v-if="article" class="article" aria-label="Artikel">
        <ArticleImage v-if="article.image_id" :article-id="article.id" :image-id="article.image_id" :alt="`Bild von ${article.name}`" />
        <div class="article__text">
          <span class="article__eyebrow">Artikel · {{ article.group_name }}</span>
          <h2 class="article__name">{{ [article.name, article.model].filter(Boolean).join(' ') }}</h2>
          <span class="muted">{{ [article.manufacturer, article.category, article.max_washes ? `max. ${article.max_washes} Wäschen` : '', article.retire_after_years ? `Aussonderung nach ${article.retire_after_years} Jahren` : ''].filter(Boolean).join(' · ') || 'Keine weiteren Basisdaten' }}</span>
        </div>
        <div class="article__actions">
          <Button v-if="canCreate" label="Stück hinzufügen" icon="pi pi-plus" size="small" @click="newFromArticle = true" />
          <RouterLink v-if="canMasterData" :to="{ name: 'equipment-articles', query: { id: String(article.id) } }" class="text-link">Artikel bearbeiten</RouterLink>
        </div>
      </section>
      <p v-else-if="suggestionCount && canMasterData && browse === 'tree'" class="hint">
        <i class="pi pi-lightbulb" aria-hidden="true"></i>
        {{ suggestionCount }} Artikel lassen sich aus dem Bestand vorschlagen.
        <RouterLink :to="{ name: 'equipment-articles' }" class="text-link">Ansehen und übernehmen</RouterLink>
      </p>
      <p class="summary">
        <strong>{{ total.toLocaleString('de-DE') }}</strong> {{ total === 1 ? 'Stück' : 'Stücke' }}<template v-if="!selected.status.includes('retired')"> · ausgesonderte ausgeblendet</template>
      </p>
      <StateView v-if="state" :kind="state" @retry="reload" />
      <StateView v-else-if="!loading && !rows.length" kind="empty" title="Keine Stücke" message="Für diese Filter gibt es keine Stücke." />
      <div v-else class="table-wrap">
        <table class="table">
          <thead>
            <tr>
              <th scope="col" class="col-pick">
                <Checkbox :model-value="allPicked" binary :input-id="'pick-all'" aria-label="Alle sichtbaren auswählen" @update:model-value="toggleAll" />
              </th>
              <th scope="col">Stück</th>
              <th scope="col">Wo / wer</th>
              <th scope="col">Status</th>
              <th scope="col">Nächste Prüfung</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in rows" :key="row.id" :class="{ 'is-open': detailId === row.id }">
              <td class="col-pick"><Checkbox v-model="picked" :value="row.id" :input-id="`pick-${row.id}`" :aria-label="`${row.name} ${row.number} auswählen`" /></td>
              <td>
                <button type="button" class="asset" @click="openDetail(row.id)">
                  <span class="asset__name">{{ row.name }}</span>
                  <span class="mono">{{ [row.group.code, row.number].filter(Boolean).join('-') }}<template v-if="row.model || row.size"> · {{ [row.model, row.size].filter(Boolean).join(' · ') }}</template></span>
                </button>
              </td>
              <td class="place" data-label="Wo">{{ row.place_label || '–' }}</td>
              <td data-label="Status"><StatusBadge :label="row.status_display" :severity="statusSeverity[row.status]" /></td>
              <td data-label="Fällig">
                <DueBadge v-if="row.next_due" :date="row.next_due.date" :bucket="row.next_due.bucket" />
                <span v-else class="muted">–</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-if="rows.length < total" class="more">
        <Button :label="`Weitere ${Math.min(PAGE, total - rows.length)} laden`" text :loading="loading" @click="loadMore" />
      </div>
    </section>

    <aside v-if="wide && detailId" class="detail" aria-label="Stück">
      <div class="detail__bar">
        <span class="muted">Details</span>
        <Button icon="pi pi-times" text rounded severity="secondary" aria-label="Details schließen" @click="closeDetail" />
      </div>
      <StateView v-if="detailState" :kind="detailState" @retry="detailId && openDetail(detailId)" />
      <AssetDetailPanel v-else-if="detail" :asset="detail">
        <template #actions><AssetActions :asset="detail" @changed="onChanged" /></template>
      </AssetDetailPanel>
    </aside>
    <Drawer v-if="!wide" v-model:visible="drawerOpen" position="right" class="detail-drawer" header="Stück" @hide="closeDetail">
      <StateView v-if="detailState" :kind="detailState" @retry="detailId && openDetail(detailId)" />
      <AssetDetailPanel v-else-if="detail" :asset="detail">
        <template #actions><AssetActions :asset="detail" @changed="onChanged" /></template>
      </AssetDetailPanel>
    </Drawer>

    <AppDialog kind="short" v-model:visible="loadOpen" header="Verladen" :style="{ width: 'min(28rem, 96vw)' }">
      <form class="form" @submit.prevent="runBulk('load')">
        <label class="field"><span>Fahrzeug</span>
          <Select v-model="loadVehicle" :options="vehicles" option-label="label" option-value="id" placeholder="Fahrzeug wählen" show-clear />
        </label>
        <label v-if="loadVehicle" class="field"><span>Geräteraum</span><InputText v-model="loadCompartment" maxlength="10" placeholder="z. B. G3" /></label>
        <p class="muted">{{ loadVehicle ? 'Ausgaben an Personen werden dabei beendet.' : 'Ohne Fahrzeug werden die Stücke abgeladen.' }}</p>
        <div class="form__buttons">
          <Button label="Abbrechen" text severity="secondary" type="button" @click="loadOpen = false" />
          <Button :label="loadVehicle ? `${picked.length} verladen` : `${picked.length} abladen`" type="submit" :loading="busy" />
        </div>
      </form>
    </AppDialog>

    <AppDialog kind="short" v-model:visible="storeOpen" header="Auf Lagerplatz einlagern" :style="{ width: 'min(28rem, 96vw)' }">
      <form class="form" @submit.prevent="runStore">
        <label class="field"><span>Lagerplatz</span>
          <Select v-model="storeRoom" :options="rooms" option-label="name" option-value="id" placeholder="Lagerplatz wählen" filter empty-message="Noch keine Lagerplätze angelegt" />
        </label>
        <p class="muted">Ausgaben an Personen und Verladungen auf Fahrzeuge werden dabei beendet.</p>
        <RouterLink :to="{ name: 'inventory-locations' }" class="text-link">Lagerorte im Inventar pflegen</RouterLink>
        <div class="form__buttons">
          <Button label="Abbrechen" text severity="secondary" type="button" @click="storeOpen = false" />
          <Button :label="`${picked.length} einlagern`" type="submit" :disabled="!storeRoom" :loading="busy" />
        </div>
      </form>
    </AppDialog>

    <AppDialog kind="short" v-model:visible="statusOpen" header="Status setzen" :style="{ width: 'min(26rem, 96vw)' }">
      <form class="form" @submit.prevent="runBulk('status')">
        <div class="chips" role="radiogroup" aria-label="Status">
          <button v-for="option in statusOptions" :key="option.value" type="button" role="radio" class="chip" :class="{ 'chip--on': bulkStatus === option.value }" :aria-checked="bulkStatus === option.value" @click="bulkStatus = option.value">{{ option.label }}</button>
        </div>
        <div class="form__buttons">
          <Button label="Abbrechen" text severity="secondary" type="button" @click="statusOpen = false" />
          <Button :label="`Für ${picked.length} setzen`" type="submit" :loading="busy" />
        </div>
      </form>
    </AppDialog>

    <AppDialog kind="short" v-model:visible="recallOpen" header="Rückruf oder Sicherheitsmeldung" :style="{ width: 'min(28rem, 96vw)' }">
      <form class="form" @submit.prevent="runRecall">
        <label class="field"><span>Worum geht es?</span><InputText v-model="recallTitle" maxlength="110" placeholder="z. B. Rückruf Ausatemventil, Baujahr 2019" required /></label>
        <p class="muted">{{ picked.length === 1 ? 'Das Stück wird' : `Alle ${picked.length} Stücke werden` }} gesperrt und in der zuständigen Werkstatt als ein Paket eingeplant. Einsatzbereit wird jedes erst nach Prüfung oder Reparatur.</p>
        <p v-if="workPackages.error" class="muted" role="alert">{{ workPackages.error }}</p>
        <div class="form__buttons">
          <Button label="Abbrechen" text severity="secondary" type="button" @click="recallOpen = false" />
          <Button label="Sperren" severity="danger" type="submit" :disabled="!recallTitle.trim()" :loading="workPackages.busy" />
        </div>
      </form>
    </AppDialog>

    <AppDialog kind="short" v-model:visible="retireOpen" :header="`${picked.length} ${picked.length === 1 ? 'Stück' : 'Stücke'} aussondern`" :style="{ width: 'min(28rem, 96vw)' }">
      <form class="form" @submit.prevent="runBulk('retire')">
        <div class="chips" role="radiogroup" aria-label="Grund">
          <button v-for="option in reasonOptions" :key="option" type="button" role="radio" class="chip" :class="{ 'chip--on': retireReason === option }" :aria-checked="retireReason === option" @click="retireReason = retireReason === option ? '' : option">{{ option }}</button>
        </div>
        <InputText v-model="retireReason" maxlength="30" placeholder="oder eigenen Grund eingeben" aria-label="Grund" />
        <label class="field"><span>Ausgesondert am</span><InputText v-model="retireDate" type="date" required /></label>
        <p class="muted">Zuteilungen und Prüffristen entfallen; der Verlauf bleibt erhalten.</p>
        <div class="form__buttons">
          <Button label="Abbrechen" text severity="secondary" type="button" @click="retireOpen = false" />
          <Button label="Aussondern" severity="danger" type="submit" :loading="busy" />
        </div>
      </form>
    </AppDialog>

    <AppDialog v-model:visible="articleOpen" header="Artikel zuordnen" :style="{ width: 'min(30rem, 96vw)' }">
      <form class="form" @submit.prevent="runAssignArticle">
        <p v-if="pickedGroups.length > 1" class="muted">Bitte nur Stücke einer Gerätegruppe auswählen – ein Artikel gehört zu genau einer Gruppe.</p>
        <template v-else>
          <label class="field"><span>Artikel</span>
            <Select v-model="articleChoice" :options="articleOptions" option-label="label" option-value="id" placeholder="Artikel wählen" filter empty-message="Für diese Gruppe gibt es noch keine Artikel" />
          </label>
          <p class="muted">Bezeichnung, Typ, Hersteller und Kategorie der Stücke werden aus dem Artikel übernommen – auch in MPF.</p>
        </template>
        <RouterLink :to="{ name: 'equipment-articles' }" class="text-link">Artikel verwalten</RouterLink>
        <div class="form__buttons">
          <Button label="Abbrechen" text severity="secondary" type="button" @click="articleOpen = false" />
          <Button :label="`${picked.length} zuordnen`" type="submit" :disabled="!articleChoice || pickedGroups.length > 1" :loading="busy" />
        </div>
      </form>
    </AppDialog>

    <AppDialog kind="short" v-model:visible="setOpen" header="Set bilden" :style="{ width: 'min(28rem, 96vw)' }">
      <form class="form" @submit.prevent="runCreateSet">
        <label class="field"><span>Name des Sets</span><InputText v-model="setName" maxlength="100" placeholder="z. B. Loop-System 1" required /></label>
        <label class="field"><span>Barcode des Sets (optional)</span><InputText v-model="setBarcode" maxlength="60" /></label>
        <p class="muted">Die {{ picked.length }} Stücke werden künftig zusammen ausgegeben, zurückgenommen und geprüft. Jedes bleibt einzeln erhalten – auch in MPF.</p>
        <div class="form__buttons">
          <Button label="Abbrechen" text severity="secondary" type="button" @click="setOpen = false" />
          <Button label="Set bilden" type="submit" :disabled="!setName.trim()" :loading="busy" />
        </div>
      </form>
    </AppDialog>

    <AssetEditDialog v-if="newFromArticle && article" v-model:visible="newFromArticle" mode="new" :article="article" @saved="onArticlePieceCreated" />
    <BulkInspectDialog v-if="inspectOpen" v-model:visible="inspectOpen" :assets="pickedRows" @done="afterBulk" />
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import AppDialog from '@/components/common/AppDialog.vue'
import Drawer from 'primevue/drawer'
import InputText from 'primevue/inputtext'
import Select from 'primevue/select'
import { useToast } from 'primevue/usetoast'
import { useLinkedRecord } from '@/composables/useLinkedRecord'
import StateView, { stateForError, type StateKind } from '@/components/common/StateView.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import ArticleImage from '@/components/equipment/ArticleImage.vue'
import AssetActions from '@/components/equipment/AssetActions.vue'
import AssetDetailPanel from '@/components/equipment/AssetDetailPanel.vue'
import BulkInspectDialog from '@/components/equipment/BulkInspectDialog.vue'
import DueBadge from '@/components/equipment/DueBadge.vue'
import { useWorkPackagesStore } from '@/stores/workPackages'
import { equipmentApi } from '@/api/equipment'
import { useAuthStore } from '@/stores/auth'
import AssetEditDialog from '@/components/equipment/AssetEditDialog.vue'
import StockTree from '@/components/equipment/StockTree.vue'
import type { Article, Asset, AssetDetail, AssetStatus, StockFacets, StorageRoom, TreeNode } from '@/types/equipment'
import { classifyApiError, getApiErrorMessage } from '@/utils/apiError'
import { statusSeverity } from '@/utils/equipmentDue'

const PAGE = 100
const route = useRoute()
const router = useRouter()
const toast = useToast()
const auth = useAuthStore()
const canChange = computed(() => auth.hasPerm('equipment.change_asset'))
const canInspect = computed(() => auth.hasPerm('equipment.add_assetinspection'))

const csv = (value: unknown) => (typeof value === 'string' && value ? value.split(',') : [])
const selected = reactive<{ group: string[]; status: string[]; place: string[]; room: string[] }>({
  group: csv(route.query.group),
  status: csv(route.query.status),
  place: csv(route.query.place),
  room: csv(route.query.room),
})
const searchText = ref(typeof route.query.q === 'string' ? route.query.q : '')
const search = ref(searchText.value)
const retireDue = ref(route.query.retire_due === '1')
const stale = ref(route.query.stale === '1')
const special = computed(() =>
  retireDue.value ? { label: 'Aussonderung fällig' } : stale.value ? { label: 'Seit über 30 Tagen defekt/Werkstatt' } : null
)

const rows = ref<Asset[]>([])
const total = ref(0)
const facets = ref<StockFacets | null>(null)
const loading = ref(false)
const state = ref<StateKind | null>('loading')
const picked = ref<number[]>([])

// Feinere Filter aus dem Bestandsbaum ("-" = ohne/leer)
type NodeKey = 'article' | 'name' | 'size' | 'vehicle' | 'compartment'
const NODE_KEYS: NodeKey[] = ['article', 'name', 'size', 'vehicle', 'compartment']
const one = (value: unknown) => (typeof value === 'string' && value ? value : undefined)
const node = reactive<Record<NodeKey, string | undefined>>(
  Object.fromEntries(NODE_KEYS.map((k) => [k, one(route.query[k])])) as Record<NodeKey, string | undefined>
)
const treeKey = ref<string | null>(one(route.query.node) ?? null)
const treeReload = ref(0)
const browse = ref<'tree' | 'filter'>(
  (() => { try { return localStorage.getItem('equipment.browse') === 'filter' ? 'filter' : 'tree' } catch { return 'tree' } })()
)
function setBrowse(value: 'tree' | 'filter') {
  browse.value = value
  try { localStorage.setItem('equipment.browse', value) } catch { /* nur Komfort */ }
}

const filterParams = computed(() => ({
  group: selected.group.join(',') || undefined,
  status: selected.status.join(',') || undefined,
  place: selected.place.join(',') || undefined,
  room: selected.room.join(',') || undefined,
  ...Object.fromEntries(NODE_KEYS.map((k) => [k, node[k]])),
  node: treeKey.value ?? undefined,
  q: search.value.trim() || undefined,
  retire_due: retireDue.value ? '1' : undefined,
  stale: stale.value ? '1' : undefined,
}))
const hasFilters = computed(() => Object.values(filterParams.value).some(Boolean))

// Am Handy: Baum/Filter einklappbar, damit die Liste nicht unter dem Baum verschwindet
const narrowMedia = window.matchMedia('(max-width: 899px)')
const narrow = ref(narrowMedia.matches)
const panelOpen = ref(!treeKey.value)
const pickedLabel = ref('')
const onNarrow = () => (narrow.value = narrowMedia.matches)
narrowMedia.addEventListener('change', onNarrow)
onBeforeUnmount(() => narrowMedia.removeEventListener('change', onNarrow))
const panelSummary = computed(() => {
  if (treeKey.value) return pickedLabel.value || 'Auswahl aktiv'
  const count = Object.values(selected).reduce((sum, values) => sum + values.length, 0)
  return count ? `${count} Filter aktiv` : 'Alles'
})

function pickNode(picked: TreeNode) {
  resetFilters()
  treeKey.value = picked.key
  pickedLabel.value = picked.label
  if (narrow.value) panelOpen.value = false // Auswahl getroffen: Liste zeigen
  for (const [key, value] of Object.entries(picked.filter)) {
    if (key === 'group' || key === 'room' || key === 'place') selected[key] = [value]
    else if ((NODE_KEYS as string[]).includes(key)) node[key as NodeKey] = value
  }
}

// Artikel-Kopf über der Liste, wenn ein Artikel gewählt ist
const canCreate = computed(() => auth.hasPerm('equipment.add_asset'))
const canMasterData = computed(() => auth.hasPerm('catalogs.change_valuelistentry') || auth.hasPerm('equipment.change_inspectiontype'))
const article = ref<Article | null>(null)
const newFromArticle = ref(false)
watch(
  () => node.article,
  async (id) => {
    article.value = null
    if (!id || !/^\d+$/.test(id)) return
    try {
      article.value = (await equipmentApi.article(Number(id))).data
    } catch {
      article.value = null
    }
  },
  { immediate: true }
)
const suggestionCount = ref(0)
onMounted(async () => {
  if (!canMasterData.value) return
  try {
    suggestionCount.value = new Set((await equipmentApi.articleSuggestions()).data.items.map((i) => i.key)).size
  } catch {
    suggestionCount.value = 0
  }
})
function onArticlePieceCreated(asset: AssetDetail) {
  newFromArticle.value = false
  treeReload.value += 1
  void reload()
  void openDetail(asset.id)
}

const facetBlocks = computed(() => {
  const f = facets.value
  if (!f) return []
  return [
    { key: 'group' as const, title: 'Gerätegruppe', options: f.group },
    { key: 'status' as const, title: 'Status', options: f.status },
    { key: 'place' as const, title: 'Wo', options: f.place },
    ...(f.room?.length ? [{ key: 'room' as const, title: 'Lagerplatz', options: f.room }] : []),
  ]
})

async function reload() {
  loading.value = true
  try {
    const [list, facetResponse] = await Promise.all([
      equipmentApi.assets({ ...filterParams.value, limit: PAGE, offset: 0 }),
      equipmentApi.facets(filterParams.value),
    ])
    rows.value = list.data.results
    total.value = list.data.count
    facets.value = facetResponse.data
    state.value = null
  } catch (error) {
    state.value = stateForError(classifyApiError(error))
  } finally {
    loading.value = false
  }
}
async function loadMore() {
  loading.value = true
  try {
    const list = await equipmentApi.assets({ ...filterParams.value, limit: PAGE, offset: rows.value.length })
    rows.value = [...rows.value, ...list.data.results]
  } finally {
    loading.value = false
  }
}

let timer: ReturnType<typeof setTimeout> | undefined
watch(searchText, (value) => {
  clearTimeout(timer)
  timer = setTimeout(() => (search.value = value), 300)
})
watch(filterParams, (value) => {
  picked.value = []
  const query: Record<string, string> = {}
  for (const [key, v] of Object.entries(value)) if (v) query[key] = String(v)
  if (detailId.value) query.asset = String(detailId.value)
  void router.replace({ query })
  void reload()
})

function resetFilters() {
  selected.group = []
  selected.status = []
  selected.place = []
  selected.room = []
  for (const key of NODE_KEYS) node[key] = undefined
  treeKey.value = null
  searchText.value = ''
  search.value = ''
  clearSpecial()
}
function clearSpecial() {
  retireDue.value = false
  stale.value = false
}

const allPicked = computed(() => rows.value.length > 0 && rows.value.every((r) => picked.value.includes(r.id)))
function toggleAll(value: boolean) {
  picked.value = value ? rows.value.map((r) => r.id) : []
}
const pickedRows = computed(() => rows.value.filter((r) => picked.value.includes(r.id)))

// --- Detail ---------------------------------------------------------------------------------------
const media = window.matchMedia('(min-width: 1200px)')
const wide = ref(media.matches)
const onMedia = () => (wide.value = media.matches)
media.addEventListener('change', onMedia)
onBeforeUnmount(() => media.removeEventListener('change', onMedia))
const detailId = ref<number | null>(null)
const detail = ref<AssetDetail | null>(null)
const detailState = ref<StateKind | null>(null)
const drawerOpen = ref(false)

async function openDetail(id: number) {
  detailId.value = id
  drawerOpen.value = !wide.value
  detailState.value = 'loading'
  void router.replace({ query: { ...route.query, asset: String(id) } })
  try {
    detail.value = (await equipmentApi.asset(id)).data
    detailState.value = null
  } catch (error) {
    detailState.value = stateForError(classifyApiError(error))
  }
}
function closeDetail() {
  detailId.value = null
  detail.value = null
  drawerOpen.value = false
  const { asset: _asset, ...rest } = route.query
  void router.replace({ query: rest })
}
function onChanged(updated: AssetDetail) {
  detail.value = updated
  detailId.value = updated.id
  const index = rows.value.findIndex((r) => r.id === updated.id)
  if (index >= 0) rows.value[index] = { ...rows.value[index], ...updated }
  else void reload()
}

// --- Mehrfachaktionen -------------------------------------------------------------------------------
const busy = ref(false)
const loadOpen = ref(false)
const statusOpen = ref(false)
const retireOpen = ref(false)
const recallOpen = ref(false)
const recallTitle = ref('')
const workPackages = useWorkPackagesStore()
const inspectOpen = ref(false)
const vehicles = ref<{ id: number; label: string }[]>([])
const loadVehicle = ref<number | null>(null)
const loadCompartment = ref('')
const bulkStatus = ref<AssetStatus>('ready')
const statusOptions: { value: AssetStatus; label: string }[] = [
  { value: 'ready', label: 'Einsatzbereit' },
  { value: 'defect', label: 'Defekt' },
  { value: 'workshop', label: 'In der Werkstatt' },
]
const reasonOptions = ['Alter', 'Defekt', 'Verschleiß', 'Verlust']
const retireReason = ref('')
const retireDate = ref(new Date().toISOString().slice(0, 10))

watch(loadOpen, async (open) => {
  if (!open || vehicles.value.length) return
  vehicles.value = (await equipmentApi.vehicles()).data.map((v) => ({ id: v.id, label: [v.name, v.plate].filter(Boolean).join(' · ') }))
})

function openBulkInspect() {
  inspectOpen.value = true
}

async function runRecall() {
  const result = await workPackages.recall(picked.value, recallTitle.value.trim())
  if (!result) return
  const without = result.without_workshop.length
  toast.add({ severity: without ? 'warn' : 'success', summary: `${result.blocked} Stücke gesperrt`, detail: without ? `Für ${without} ist keine Werkstatt zuständig.` : 'Die Werkstatt hat ein Arbeitspaket bekommen.', life: 5000 })
  recallOpen.value = false
  afterBulk()
}

async function runBulk(action: 'load' | 'status' | 'retire') {
  busy.value = true
  try {
    const payload =
      action === 'load'
        ? { assets: picked.value, action, vehicle: loadVehicle.value, compartment: loadCompartment.value }
        : action === 'status'
          ? { assets: picked.value, action, status: bulkStatus.value }
          : { assets: picked.value, action, reason: retireReason.value.trim(), date: retireDate.value }
    const { data } = await equipmentApi.bulk(payload)
    const failed = data.results.filter((r) => r.status === 'error')
    toast.add({
      severity: failed.length ? 'warn' : 'success',
      summary: `${data.done} ${data.done === 1 ? 'Stück' : 'Stücke'} geändert`,
      detail: failed.length ? `${failed.length} nicht geändert: ${failed[0]?.error ?? ''}` : undefined,
      life: 4000,
    })
    loadOpen.value = statusOpen.value = retireOpen.value = false
    afterBulk()
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht gespeichert', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 8000 })
  } finally {
    busy.value = false
  }
}
const storeOpen = ref(false)
const storeRoom = ref<number | null>(null)
const rooms = ref<StorageRoom[]>([])
watch(storeOpen, async (open) => {
  if (open) rooms.value = (await equipmentApi.rooms()).data.rooms
})
async function runStore() {
  if (!storeRoom.value) return
  busy.value = true
  try {
    const { data } = await equipmentApi.storeInRoom(storeRoom.value, picked.value)
    const failed = data.results.filter((r) => r.status === 'error')
    toast.add({
      severity: failed.length ? 'warn' : 'success',
      summary: `${data.done} ${data.done === 1 ? 'Stück' : 'Stücke'} eingelagert`,
      detail: failed.length ? `${failed.length} nicht eingelagert: ${failed[0]?.error ?? ''}` : undefined,
      life: 4000,
    })
    storeOpen.value = false
    afterBulk()
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht gespeichert', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 8000 })
  } finally {
    busy.value = false
  }
}
// --- Artikel zuordnen (Mehrfachaktion) -------------------------------------------------------------
const articleOpen = ref(false)
const articleChoice = ref<number | null>(null)
const articleOptions = ref<{ id: number; label: string }[]>([])
const pickedGroups = computed(() => [...new Set(pickedRows.value.map((r) => r.group.code))])
watch(articleOpen, async (open) => {
  if (!open) return
  articleChoice.value = null
  const group = pickedGroups.value.length === 1 ? pickedGroups.value[0] : undefined
  articleOptions.value = group
    ? (await equipmentApi.articles(group)).data.map((a) => ({ id: a.id, label: `${[a.name, a.model].filter(Boolean).join(' ')} (${a.count})` }))
    : []
})
async function runAssignArticle() {
  if (!articleChoice.value) return
  busy.value = true
  try {
    const { data } = await equipmentApi.assignArticle(articleChoice.value, picked.value)
    const failed = data.results.filter((r) => r.status === 'error')
    toast.add({
      severity: failed.length ? 'warn' : 'success',
      summary: `${data.done} ${data.done === 1 ? 'Stück' : 'Stücke'} zugeordnet`,
      detail: failed.length ? `${failed.length} nicht zugeordnet: ${failed[0]?.error ?? ''}` : 'Bezeichnung, Typ und Hersteller kommen jetzt aus dem Artikel.',
      life: 4000,
    })
    articleOpen.value = false
    afterBulk()
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht gespeichert', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 8000 })
  } finally {
    busy.value = false
  }
}

// --- Set bilden ----------------------------------------------------------------------------------
const setOpen = ref(false)
const setName = ref('')
const setBarcode = ref('')
async function runCreateSet() {
  busy.value = true
  try {
    await equipmentApi.createSet({ name: setName.value.trim(), barcode: setBarcode.value.trim(), assets: picked.value })
    toast.add({ severity: 'success', summary: `Set „${setName.value.trim()}“ gebildet`, life: 3000 })
    setOpen.value = false
    afterBulk()
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht gebildet', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 8000 })
  } finally {
    busy.value = false
  }
}

function afterBulk() {
  treeReload.value += 1
  picked.value = []
  void reload()
  if (detailId.value) void openDetail(detailId.value)
}

onMounted(() => {
  void reload()
  const asset = Number(route.query.asset)
  if (asset) void openDetail(asset)
})
useLinkedRecord('asset', () => detailId.value, (id) => void openDetail(id))
</script>

<style scoped>
.stock { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-2); align-items: start; }
@media (min-width: 900px) { .stock { grid-template-columns: 19rem minmax(0, 1fr); } }
@media (min-width: 1200px) { .stock--detail { grid-template-columns: 19rem minmax(0, 1fr) minmax(22rem, 26rem); } }
.filters { display: grid; gap: var(--jf-space-2); align-content: start; }
.filters__panel { display: grid; gap: var(--jf-space-2); align-content: start; min-width: 0; }
.fold { display: flex; align-items: center; gap: var(--jf-space-1-5); min-height: var(--jf-touch-target); padding: var(--jf-space-1) var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; text-align: left; cursor: pointer; }
.fold:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.fold__text { flex: 1; display: grid; min-width: 0; }
.fold__title { font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); letter-spacing: 0.06em; text-transform: uppercase; color: var(--jf-color-text-muted); }
.fold__current { font-weight: var(--jf-weight-semibold); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.browse { display: flex; gap: 2px; padding: 3px; border-radius: var(--jf-radius-md); background: var(--jf-color-ground); }
.browse__tab { flex: 1; display: inline-flex; align-items: center; justify-content: center; gap: var(--jf-space-1); min-height: 2.5rem; border: 0; border-radius: var(--jf-radius-sm, 6px); background: transparent; color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); cursor: pointer; }
.browse__tab.is-on { background: var(--jf-color-card); box-shadow: 0 0 0 1px var(--jf-color-border); }
.browse__tab:focus-visible { outline: var(--jf-focus-ring); }
.article { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--jf-space-1-5); padding: var(--jf-space-1-5) var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
.article__text { display: grid; gap: 2px; min-width: 0; }
.article__eyebrow { font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); letter-spacing: 0.06em; text-transform: uppercase; color: var(--jf-color-text-muted); }
.article__name { margin: 0; font-size: var(--jf-text-lg); }
.article__actions { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1-5); }
.hint { margin: 0; display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1); padding: var(--jf-space-1) var(--jf-space-1-5); border-radius: var(--jf-radius-md); background: var(--jf-color-ground); font-size: var(--jf-text-sm); }
.search { display: flex; align-items: center; gap: var(--jf-space-1); min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1-5); border: 1px solid var(--p-form-field-border-color); border-radius: var(--jf-radius-md); background: var(--p-form-field-background); color: var(--jf-color-text-muted); }
.search input { flex: 1; min-width: 0; border: 0; background: transparent; color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); }
.search input:focus { outline: 0; }
.search:focus-within { outline: var(--jf-focus-ring); outline-offset: 2px; }
.special { display: flex; align-items: center; justify-content: space-between; gap: var(--jf-space-1); padding: var(--jf-space-1) var(--jf-space-1-5); border-radius: var(--jf-radius-md); background: var(--jf-color-selected); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.facet { margin: 0; padding: 0; border: 0; display: grid; gap: 2px; }
.facet legend { padding: 0 0 var(--jf-space-0-5); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); letter-spacing: 0.06em; text-transform: uppercase; color: var(--jf-color-text-muted); }
.facet__option { display: flex; align-items: center; gap: var(--jf-space-1); min-height: 2.25rem; font-size: var(--jf-text-sm); cursor: pointer; }
.facet__label { flex: 1; }
.facet__count { font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
.text-link { justify-self: start; border: 0; background: none; padding: 0; color: var(--jf-color-primary); font: inherit; font-size: var(--jf-text-sm); text-decoration: underline; cursor: pointer; }
.list { display: grid; gap: var(--jf-space-1); min-width: 0; }
.summary { margin: 0; font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
.bulkbar { position: sticky; top: var(--jf-space-1); z-index: 2; display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1); padding: var(--jf-space-1) var(--jf-space-1-5); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); border: 1px solid var(--jf-color-primary); }
.bulkbar__count { font-weight: var(--jf-weight-semibold); margin-right: var(--jf-space-1); }
.bulkbar__clear { margin-left: auto; }
.label-link { display: inline-flex; align-items: center; gap: 6px; text-decoration: none; }
.table-wrap { overflow-x: auto; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
.table { width: 100%; border-collapse: collapse; font-size: var(--jf-text-sm); }
.table th { text-align: left; padding: var(--jf-space-1) var(--jf-space-1); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); letter-spacing: 0.04em; text-transform: uppercase; color: var(--jf-color-text-muted); border-bottom: 1px solid var(--jf-color-border); }
.table td { padding: var(--jf-space-0-5) var(--jf-space-1); border-bottom: 1px solid var(--jf-color-border); vertical-align: middle; }
.table tr:last-child td { border-bottom: 0; }
.table tr.is-open td { background: var(--jf-color-selected); }
.col-pick { width: 2.5rem; }
.asset { display: grid; gap: 2px; padding: var(--jf-space-0-5) 0; border: 0; background: none; color: var(--jf-color-text); font: inherit; text-align: left; cursor: pointer; min-height: 2.75rem; }
.asset:focus-visible { outline: var(--jf-focus-ring); }
.asset__name { font-weight: var(--jf-weight-semibold); }
.mono { font-family: ui-monospace, Consolas, monospace; font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
.place { color: var(--jf-color-text-muted); }
.muted { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); margin: 0; }
.more { display: flex; justify-content: center; }
.detail { position: sticky; top: var(--jf-space-1); max-height: calc(100vh - 2rem); overflow: auto; padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
.detail__bar { display: flex; align-items: center; justify-content: space-between; margin-bottom: var(--jf-space-1); }
.form { display: grid; gap: var(--jf-space-1-5); }
.form :deep(input), .form :deep(.p-select) { width: 100%; }
.field { display: grid; gap: 4px; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.form__buttons { display: flex; justify-content: flex-end; gap: var(--jf-space-1); }
.chips { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.chip { min-height: 2.5rem; padding: 0 var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: 999px; background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); cursor: pointer; }
.chip:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.chip--on { border-color: var(--jf-color-primary); background: var(--jf-color-selected); color: var(--jf-color-primary); font-weight: var(--jf-weight-semibold); }
@media (max-width: 640px) {
  .table thead { display: none; }
  .table tr { display: grid; grid-template-columns: 2.5rem 1fr auto; gap: 2px var(--jf-space-1); padding: var(--jf-space-1); border-bottom: 1px solid var(--jf-color-border); }
  .table td { border: 0; padding: 0; }
  .table td.col-pick { grid-row: span 3; }
  .table td[data-label="Status"] { grid-column: 3; grid-row: 1; }
  .table td.place, .table td[data-label="Fällig"] { grid-column: 2 / span 2; }
}
</style>
