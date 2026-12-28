<template>
  <div class="due">
    <div class="due__head">
      <p class="due__lead">Was wann geprüft werden muss – und wo es gerade ist.</p>
      <Button label="CSV" icon="pi pi-download" severity="secondary" outlined size="small" :loading="exporting" @click="exportCsv" />
    </div>

    <StateView v-if="state" :kind="state" @retry="reload" />
    <template v-else>
      <section class="kpis" aria-label="Fälligkeiten">
        <button
          v-for="kpi in kpis"
          :key="kpi.key"
          type="button"
          class="kpi"
          :class="[`kpi--${kpi.key}`, { 'is-active': filters.bucket === kpi.key }]"
          :aria-pressed="filters.bucket === kpi.key"
          @click="toggleBucket(kpi.key)"
        >
          <span class="kpi__label">{{ kpi.label }}</span>
          <span class="kpi__value">{{ kpi.count }}</span>
          <span class="kpi__hint">{{ filters.bucket === kpi.key ? 'Filter aktiv · erneut tippen zum Lösen' : 'antippen zum Filtern' }}</span>
        </button>
      </section>

      <section class="toolbar" aria-label="Filter">
        <label class="search">
          <i class="pi pi-search" aria-hidden="true"></i>
          <input v-model="searchText" type="search" placeholder="Nummer, Barcode, Bezeichnung oder Person" aria-label="Prüffristen durchsuchen" />
        </label>
        <div class="chips" role="group" aria-label="Gerätegruppe">
          <button
            v-for="option in summary?.facets.group ?? []"
            :key="option.value"
            type="button"
            class="chip"
            :aria-pressed="selectedGroups.includes(option.value)"
            @click="toggleGroup(option.value)"
          >
            {{ option.label }} <span class="chip__count">{{ option.count }}</span>
          </button>
        </div>
        <MultiSelect
          v-model="selectedTypes"
          :options="summary?.facets.type ?? []"
          option-label="label"
          option-value="value"
          placeholder="Alle Prüfarten"
          display="chip"
          filter
          :max-selected-labels="2"
          class="type-filter"
          aria-label="Prüfart"
        >
          <template #option="{ option }">{{ option.label }} <span class="muted">({{ option.count }})</span></template>
        </MultiSelect>
        <div class="toolbar__row">
          <SegmentedControl v-model="groupBy" :options="groupOptions" label="Gruppieren nach" />
          <button v-if="hasFilters" type="button" class="text-link" @click="resetFilters">Filter zurücksetzen</button>
        </div>
      </section>

      <div class="body" :class="{ 'body--with-detail': wide && selectedAssetId }">
        <section class="list" aria-live="polite" :aria-busy="loading">
          <p class="list__summary">
            <strong>{{ totalRows }}</strong> {{ totalRows === 1 ? 'Fälligkeit' : 'Fälligkeiten' }}{{ filters.bucket ? ` · ${bucketLabel}` : '' }}
          </p>
          <StateView v-if="!loading && !totalRows" kind="empty" title="Nichts fällig" message="Für diese Auswahl ist keine Prüfung fällig." />
          <div v-for="section in visibleSections" :key="section.key" class="section">
            <button type="button" class="section__head" :aria-expanded="!collapsed.has(section.key)" @click="toggleSection(section.key)">
              <i :class="collapsed.has(section.key) ? 'pi pi-chevron-right' : 'pi pi-chevron-down'" aria-hidden="true"></i>
              <span class="section__label">{{ section.label }}</span>
              <span class="section__count">{{ section.count }}</span>
            </button>
            <ul v-if="!collapsed.has(section.key)" class="rows">
              <li v-for="row in rowsBySection.get(section.key) ?? []" :key="row.id" class="row" :class="{ 'is-selected': selectedAssetId === row.asset.id }">
                <Checkbox v-model="picked" :value="row.id" :input-id="`pick-${row.id}`" :aria-label="`${row.asset.name} ${row.asset.number} für den Laufzettel auswählen`" />
                <button type="button" class="row__main" @click="openAsset(row.asset.id)">
                  <span class="row__title">
                    {{ row.asset.name }}
                    <span class="mono">{{ row.asset.number }}</span>
                    <span v-if="row.asset.size" class="muted">· {{ row.asset.size }}</span>
                  </span>
                  <span class="row__meta">
                    <span>{{ row.title }}</span>
                    <span v-if="groupBy !== 'group'">· {{ row.asset.group.name }}</span>
                    <span v-if="groupBy !== 'location' && row.asset.place_label">· {{ row.asset.place_label }}</span>
                    <span v-else-if="groupBy === 'location' && row.asset.member">· {{ row.asset.member.name }}</span>
                    <span v-if="row.asset.status !== 'ready'" class="row__status">· {{ row.asset.status_display }}</span>
                  </span>
                </button>
                <DueBadge :date="row.due_date" :bucket="row.bucket" />
              </li>
              <li v-if="(rowsBySection.get(section.key)?.length ?? 0) < section.count" class="row row--more">
                <span class="muted">{{ section.count - (rowsBySection.get(section.key)?.length ?? 0) }} weitere</span>
                <Button label="Mehr laden" text size="small" :loading="loading" @click="loadMore" />
              </li>
            </ul>
          </div>
        </section>

        <aside v-if="wide && selectedAssetId" class="detail" aria-label="Stück">
          <div class="detail__bar">
            <span class="muted">Details</span>
            <Button icon="pi pi-times" text rounded severity="secondary" aria-label="Details schließen" @click="closeAsset" />
          </div>
          <StateView v-if="detailState" :kind="detailState" @retry="openAsset(selectedAssetId)" />
          <AssetDetailPanel v-else-if="detail" :asset="detail">
            <template #actions><AssetActions :asset="detail" @changed="onAssetChanged" /></template>
          </AssetDetailPanel>
        </aside>
      </div>

      <div v-if="picked.length" class="selection-bar" role="region" aria-label="Auswahl">
        <span><strong>{{ picked.length }}</strong> ausgewählt</span>
        <Button v-if="props.workshop" label="In die Werkstatt holen" icon="pi pi-inbox" severity="secondary" @click="takeIntoWorkshop" />
        <Button label="Laufzettel drucken" icon="pi pi-print" severity="secondary" @click="openRouteSheet" />
        <Button v-if="canInspect" label="Als bestanden erfassen" icon="pi pi-check-square" @click="bulkOpen = true" />
        <Button label="Auswahl leeren" text severity="secondary" @click="picked = []" />
      </div>

      <AppDialog v-model:visible="bulkOpen" header="Serienprüfung erfassen" :style="{ width: 'min(30rem, 96vw)' }">
        <form class="bulk" @submit.prevent="recordBulk">
          <p class="muted">Alle ausgewählten Prüfungen werden als <strong>bestanden</strong> erfasst. Mängel bitte einzeln am Stück erfassen.</p>
          <ul class="bulk__list">
            <li v-for="[code, entries] in pickedByCode" :key="code"><strong>{{ entries[0]?.title || code }}</strong> · {{ entries.length }} Stück</li>
          </ul>
          <div class="bulk__row">
            <label class="field"><span>Datum</span><InputText v-model="bulkDate" type="date" required /></label>
            <label class="field"><span>Prüfstelle</span><InputText v-model="bulkPlace" placeholder="optional" /></label>
          </div>
          <Message v-if="bulkErrors.length" severity="warn" :closable="false">
            {{ bulkErrors.length }} nicht erfasst: {{ bulkErrors.slice(0, 3).join('; ') }}<template v-if="bulkErrors.length > 3"> …</template>
          </Message>
          <div class="bulk__buttons">
            <Button label="Abbrechen" text severity="secondary" type="button" @click="bulkOpen = false" />
            <Button :label="`${pickedRows.length} als bestanden speichern`" type="submit" :loading="bulkBusy" />
          </div>
        </form>
      </AppDialog>
    </template>

    <Drawer v-if="!wide" v-model:visible="drawerOpen" position="right" class="detail-drawer" header="Stück" @hide="closeAsset">
      <StateView v-if="detailState" :kind="detailState" @retry="selectedAssetId && openAsset(selectedAssetId)" />
      <AssetDetailPanel v-else-if="detail" :asset="detail">
        <template #actions><AssetActions :asset="detail" @changed="onAssetChanged" /></template>
      </AssetDetailPanel>
    </Drawer>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import AppDialog from '@/components/common/AppDialog.vue'
import Drawer from 'primevue/drawer'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import MultiSelect from 'primevue/multiselect'
import { useAuthStore } from '@/stores/auth'
import { useToast } from 'primevue/usetoast'
import SegmentedControl from '@/components/common/SegmentedControl.vue'
import StateView, { stateForError, type StateKind } from '@/components/common/StateView.vue'
import AssetActions from '@/components/equipment/AssetActions.vue'
import AssetDetailPanel from '@/components/equipment/AssetDetailPanel.vue'
import DueBadge from '@/components/equipment/DueBadge.vue'
import { equipmentApi } from '@/api/equipment'
import { classifyApiError, getApiErrorMessage } from '@/utils/apiError'
import type { AssetDetail, DueBucket, DueFilters, DueGroupBy, DueRow, DueSummary } from '@/types/equipment'

const PAGE = 300
/** Eingebettet in eine Werkstatt: nur deren Stücke, und „in die Werkstatt holen“ für die Auswahl. */
const props = defineProps<{ workshop?: number }>()
const emit = defineEmits<{ taken: [] }>()
const route = useRoute()
const router = useRouter()
const toast = useToast()
const auth = useAuthStore()

const groupOptions: { value: DueGroupBy; label: string }[] = [
  { value: 'due', label: 'Fälligkeit' },
  { value: 'location', label: 'Standort' },
  { value: 'member', label: 'Person' },
  { value: 'group', label: 'Gerätegruppe' },
  { value: 'type', label: 'Prüfart' },
]

const query = route.query
const filters = reactive<{ bucket: DueBucket | '' }>({ bucket: query.bucket === 'all' ? '' : (query.bucket as DueBucket) || 'overdue' })
const groupBy = ref<DueGroupBy>((query.group_by as DueGroupBy) || 'due')
const selectedGroups = ref<string[]>(typeof query.group === 'string' && query.group ? query.group.split(',') : [])
const selectedTypes = ref<string[]>(typeof query.type === 'string' && query.type ? [query.type] : [])
const searchText = ref(typeof query.q === 'string' ? query.q : '')
const search = ref(searchText.value)

const summary = ref<DueSummary | null>(null)
const rows = ref<DueRow[]>([])
const totalRows = ref(0)
const loading = ref(false)
const state = ref<StateKind | null>('loading')
const picked = ref<number[]>([])
const collapsed = reactive(new Set<string>())
const exporting = ref(false)

const selectedAssetId = ref<number | null>(null)
const detail = ref<AssetDetail | null>(null)
const detailState = ref<StateKind | null>(null)
const drawerOpen = ref(false)

const media = window.matchMedia('(min-width: 1100px)')
const wide = ref(media.matches)
const onMedia = () => (wide.value = media.matches)
media.addEventListener('change', onMedia)
onBeforeUnmount(() => media.removeEventListener('change', onMedia))

const currentFilters = computed<DueFilters>(() => ({
  ...(props.workshop ? { workshop: props.workshop } : {}),
  bucket: filters.bucket,
  group: selectedGroups.value.join(','),
  type: selectedTypes.value,
  q: search.value.trim(),
  group_by: groupBy.value,
}))
const kpis = computed(() => summary.value?.kpis ?? [])
const bucketLabel = computed(() => kpis.value.find((k) => k.key === filters.bucket)?.label ?? '')
const hasFilters = computed(() => Boolean(filters.bucket || selectedGroups.value.length || selectedTypes.value.length || search.value))
const visibleSections = computed(() => summary.value?.sections ?? [])
const rowsBySection = computed(() => {
  const map = new Map<string, DueRow[]>()
  for (const row of rows.value) {
    const list = map.get(row.section.key) ?? []
    list.push(row)
    map.set(row.section.key, list)
  }
  return map
})

let searchTimer: ReturnType<typeof setTimeout> | undefined
watch(searchText, (value) => {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(() => (search.value = value), 300)
})
watch(currentFilters, () => {
  void router.replace({
    query: {
      bucket: filters.bucket || undefined,
      group_by: groupBy.value === 'due' ? undefined : groupBy.value,
      group: selectedGroups.value.join(',') || undefined,
      q: search.value || undefined,
    },
  })
  void reload()
}, { deep: true })

async function reload() {
  loading.value = true
  try {
    const [summaryResponse, rowsResponse] = await Promise.all([
      equipmentApi.dueSummary(currentFilters.value),
      equipmentApi.due(currentFilters.value, PAGE, 0),
    ])
    summary.value = summaryResponse.data
    rows.value = rowsResponse.data.results
    totalRows.value = rowsResponse.data.count
    picked.value = picked.value.filter((id) => rows.value.some((row) => row.id === id))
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
    const response = await equipmentApi.due(currentFilters.value, PAGE, rows.value.length)
    rows.value = [...rows.value, ...response.data.results]
  } finally {
    loading.value = false
  }
}

function toggleBucket(key: DueBucket) {
  filters.bucket = filters.bucket === key ? '' : key
}
function toggleGroup(code: string) {
  selectedGroups.value = selectedGroups.value.includes(code)
    ? selectedGroups.value.filter((c) => c !== code)
    : [...selectedGroups.value, code]
}
function toggleSection(key: string) {
  if (collapsed.has(key)) collapsed.delete(key)
  else collapsed.add(key)
}
function resetFilters() {
  filters.bucket = ''
  selectedGroups.value = []
  selectedTypes.value = []
  searchText.value = ''
  search.value = ''
}

async function openAsset(id: number) {
  selectedAssetId.value = id
  drawerOpen.value = !wide.value
  detailState.value = 'loading'
  try {
    detail.value = (await equipmentApi.asset(id)).data
    detailState.value = null
  } catch (error) {
    detailState.value = stateForError(classifyApiError(error))
  }
}
function closeAsset() {
  selectedAssetId.value = null
  drawerOpen.value = false
}
function onAssetChanged(updated: AssetDetail) {
  detail.value = updated
  void reload()
}

// Serienprüfung: ausgewählte Fälligkeiten (je Prüfart ein Aufruf) als bestanden erfassen.
const canInspect = computed(() => auth.hasPerm('equipment.add_assetinspection'))
const bulkOpen = ref(false)
const bulkBusy = ref(false)
const bulkDate = ref(new Date().toISOString().slice(0, 10))
const bulkPlace = ref('')
const bulkErrors = ref<string[]>([])
const pickedRows = computed(() => rows.value.filter((row) => picked.value.includes(row.id)))
const pickedByCode = computed(() => {
  const groups = new Map<string, DueRow[]>()
  for (const row of pickedRows.value) groups.set(row.code.toUpperCase(), [...(groups.get(row.code.toUpperCase()) ?? []), row])
  return [...groups.entries()]
})

async function recordBulk() {
  bulkBusy.value = true
  bulkErrors.value = []
  let recorded = 0
  try {
    for (const [code, entries] of pickedByCode.value) {
      const response = await equipmentApi.inspectBulk({
        assets: entries.map((row) => row.asset.id),
        code,
        date: bulkDate.value,
        result: 'passed',
        place: bulkPlace.value,
      })
      recorded += response.data.recorded
      for (const result of response.data.results.filter((r) => r.status === 'error')) {
        const row = entries.find((e) => e.asset.id === result.asset)
        bulkErrors.value.push(`${row?.asset.name ?? result.asset} ${row?.asset.number ?? ''}: ${result.error}`)
      }
    }
    toast.add({ severity: 'success', summary: `${recorded} Prüfung${recorded === 1 ? '' : 'en'} erfasst`, life: 3000 })
    if (!bulkErrors.value.length) {
      bulkOpen.value = false
      picked.value = []
    }
    await reload()
  } catch {
    toast.add({ severity: 'error', summary: 'Serienprüfung fehlgeschlagen', detail: 'Bitte erneut versuchen.', life: 8000 })
  } finally {
    bulkBusy.value = false
  }
}

async function takeIntoWorkshop() {
  if (!props.workshop) return
  const assets = [...new Set(rows.value.filter((r) => picked.value.includes(r.id)).map((r) => r.asset.id))]
  try {
    const { data } = await equipmentApi.intake(assets, props.workshop, 'Aus der Prüfliste')
    toast.add({ severity: data.done === assets.length ? 'success' : 'warn', summary: `${data.done} ${data.done === 1 ? 'Stück' : 'Stücke'} in die Werkstatt geholt`, life: 3000 })
    picked.value = []
    emit('taken')
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht übernommen', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 8000 })
  }
}

function openRouteSheet() {
  const target = router.resolve({ name: 'equipment-route-sheet', query: { ids: picked.value.join(',') } })
  window.open(target.href, '_blank', 'noopener')
}

async function exportCsv() {
  exporting.value = true
  try {
    const response = await equipmentApi.exportCsv({ ...currentFilters.value, ids: picked.value.join(',') || undefined })
    const url = URL.createObjectURL(response.data)
    const link = document.createElement('a')
    link.href = url
    link.download = 'pruefliste.csv'
    link.click()
    URL.revokeObjectURL(url)
  } catch {
    toast.add({ severity: 'error', summary: 'Export fehlgeschlagen', detail: 'Die CSV-Datei konnte nicht erstellt werden.', life: 8000 })
  } finally {
    exporting.value = false
  }
}

onMounted(reload)
</script>

<style scoped>
.due { display: grid; gap: var(--jf-space-2); padding-bottom: 5rem; }
.due__head { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--jf-space-1); }
.due__lead { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.muted { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.mono { font-family: ui-monospace, Consolas, monospace; font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); font-weight: var(--jf-weight-medium); }
.kpis { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: var(--jf-space-1-5); }
.kpi { display: grid; gap: 2px; text-align: left; padding: var(--jf-space-1-5) var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; cursor: pointer; min-height: var(--jf-touch-target); }
.kpi:hover { border-color: var(--jf-color-text-muted); }
.kpi:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.kpi__label { font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); color: var(--jf-color-text-muted); }
.kpi__value { font-size: var(--jf-text-2xl); font-weight: var(--jf-weight-bold); line-height: 1.15; }
.kpi__hint { font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
.kpi--overdue .kpi__value { color: var(--jf-color-danger); }
.kpi--7 .kpi__value, .kpi--30 .kpi__value { color: var(--jf-color-warning); }
.kpi.is-active { border-color: var(--jf-color-primary); box-shadow: inset 0 0 0 1px var(--jf-color-primary); background: var(--jf-color-selected); }
.kpi--overdue.is-active { background: var(--jf-color-danger-surface); border-color: var(--jf-color-danger); box-shadow: inset 0 0 0 1px var(--jf-color-danger); }
.toolbar { display: grid; gap: var(--jf-space-1-5); }
.search { display: flex; align-items: center; gap: var(--jf-space-1); min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1-5); border: 1px solid var(--p-form-field-border-color); border-radius: var(--jf-radius-md); background: var(--p-form-field-background); color: var(--jf-color-text-muted); }
.search input { border: 0; background: transparent; color: var(--jf-color-text); font: inherit; width: 100%; min-width: 0; }
.search input:focus { outline: 0; }
.search:focus-within { outline: var(--jf-focus-ring); outline-offset: 2px; }
.chips { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.chip { display: inline-flex; align-items: center; gap: var(--jf-space-0-5); min-height: 2.25rem; padding: 0 var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: 999px; background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); cursor: pointer; }
.chip[aria-pressed='true'] { background: var(--jf-color-selected); color: var(--jf-color-selected-text); border-color: var(--jf-color-primary); font-weight: var(--jf-weight-semibold); }
.chip:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.chip__count { color: var(--jf-color-text-muted); font-size: var(--jf-text-xs); }
.type-filter { width: min(100%, 26rem); }
.toolbar__row { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--jf-space-1); }
.text-link { border: 0; background: none; padding: var(--jf-space-1) 0; color: var(--jf-color-primary); font: inherit; font-size: var(--jf-text-sm); cursor: pointer; text-decoration: underline; }
.body { display: grid; gap: var(--jf-space-2); align-items: start; }
.body--with-detail { grid-template-columns: minmax(0, 1fr) minmax(22rem, 28rem); }
.list { display: grid; gap: var(--jf-space-1-5); min-width: 0; }
.list__summary { margin: 0; font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
.section { border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); overflow: hidden; }
.section__head { display: flex; align-items: center; gap: var(--jf-space-1); width: 100%; min-height: var(--jf-touch-target); padding: 0 var(--jf-space-2); border: 0; background: var(--jf-color-ground); color: var(--jf-color-text); font: inherit; font-weight: var(--jf-weight-semibold); cursor: pointer; text-align: left; }
.section__head:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.section__label { flex: 1; }
.section__count { min-width: 1.75rem; padding: 0 var(--jf-space-1); border-radius: 999px; background: var(--jf-color-card); text-align: center; font-size: var(--jf-text-sm); }
.rows { list-style: none; margin: 0; padding: 0; }
.row { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; align-items: center; gap: var(--jf-space-1-5); padding: var(--jf-space-1) var(--jf-space-2); border-top: 1px solid var(--jf-color-border); }
.row.is-selected { background: var(--jf-color-selected); }
.row--more { grid-template-columns: 1fr auto; }
.row__main { display: grid; gap: 2px; min-width: 0; padding: var(--jf-space-0-5) 0; border: 0; background: none; color: var(--jf-color-text); font: inherit; text-align: left; cursor: pointer; }
.row__main:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; border-radius: var(--jf-radius-sm); }
.row__title { font-weight: var(--jf-weight-semibold); overflow-wrap: anywhere; }
.row__meta { display: flex; flex-wrap: wrap; gap: 0 var(--jf-space-0-5); font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
.row__status { color: var(--jf-color-danger); font-weight: var(--jf-weight-semibold); }
.detail { position: sticky; top: var(--jf-space-2); max-height: calc(100vh - 2 * var(--jf-space-2)); overflow: auto; padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
.detail__bar { display: flex; align-items: center; justify-content: space-between; margin: calc(-1 * var(--jf-space-1)) 0 var(--jf-space-1); }
.bulk { display: grid; gap: var(--jf-space-1-5); }
.bulk__list { margin: 0; padding-left: 1.2rem; font-size: var(--jf-text-sm); }
.bulk__row { display: grid; grid-template-columns: repeat(auto-fit, minmax(11rem, 1fr)); gap: var(--jf-space-1-5); }
.bulk .field { display: grid; gap: 4px; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.bulk .field :deep(input) { width: 100%; }
.bulk__buttons { display: flex; justify-content: flex-end; gap: var(--jf-space-1); flex-wrap: wrap; }
.selection-bar { position: fixed; left: 50%; bottom: var(--jf-space-2); transform: translateX(-50%); display: flex; align-items: center; gap: var(--jf-space-1-5); padding: var(--jf-space-1) var(--jf-space-2); border-radius: 999px; background: var(--jf-color-card); border: 1px solid var(--jf-color-border); box-shadow: var(--jf-shadow-lg); z-index: 5; max-width: calc(100vw - 2rem); flex-wrap: wrap; }
:deep(.detail-drawer) { width: min(32rem, 100vw); }

@media (max-width: 720px) {
  .kpis { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .kpi__hint { display: none; }
  .row { grid-template-columns: auto minmax(0, 1fr); padding: var(--jf-space-1) var(--jf-space-1-5); }
  .row > :last-child:not(.row__main) { grid-column: 2; justify-self: start; }
  .row--more { grid-template-columns: 1fr auto; }
}
</style>
