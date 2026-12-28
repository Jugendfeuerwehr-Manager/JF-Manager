<template>
  <Dialog
    v-model:visible="visible"
    modal
    dismissable-mask
    block-scroll
    :show-header="false"
    :position="isMobile ? 'center' : 'top'"
    :class="['global-search', { 'global-search--mobile': isMobile }]"
    :pt="{ root: { 'aria-label': 'Globale Suche' }, content: { class: 'global-search__content' } }"
    @show="onShow"
  >
    <div v-if="mobilePreview" class="mobile-preview">
      <Button label="Zurück zu den Treffern" icon="pi pi-arrow-left" text severity="secondary" class="back-button" @click="mobilePreview = null" />
      <SearchPreviewPanel :result="mobilePreview" :preview="store.previewOf(mobilePreview)" @open="to => openRecord(mobilePreview!, to)" />
    </div>

    <SearchScanner v-else-if="scanning" :searching="lookingUp" @code="onCameraCode" @cancel="stopScanning" />

    <template v-else>
      <div class="search-bar">
        <i class="pi pi-search" aria-hidden="true"></i>
        <input
          ref="input"
          v-model="query"
          type="text"
          role="combobox"
          inputmode="search"
          enterkeyhint="go"
          autocomplete="off"
          autocorrect="off"
          spellcheck="false"
          maxlength="100"
          :placeholder="isMobile ? 'Suchen …' : 'Name, Artikel, Nummer …'"
          aria-label="Alles durchsuchen"
          aria-autocomplete="list"
          aria-controls="global-search-results"
          :aria-expanded="!!sections.length"
          :aria-activedescendant="!isMobile && selected ? optionId(selected) : undefined"
          @keydown="onKeydown"
        />
        <Button v-if="query" icon="pi pi-times" text rounded severity="secondary" aria-label="Eingabe leeren" @click="clear" />
        <Button v-if="cameraAvailable" icon="pi pi-qrcode" text rounded severity="secondary" aria-label="Code mit der Kamera scannen" title="Code scannen" @click="scanning = true" />
        <Button v-if="isMobile" label="Schließen" text severity="secondary" @click="store.close()" />
      </div>

      <div class="search-scope">
        <div v-if="kinds.length > 1" class="kind-chips" role="group" aria-label="Bereich eingrenzen">
          <button v-for="chip in chips" :key="chip.kind" type="button" :aria-pressed="kind === chip.kind" @click="kind = chip.kind">{{ chip.label }}</button>
        </div>
        <span v-if="scopeName" class="scope-name"><i class="pi pi-building" aria-hidden="true"></i>Du suchst in: {{ scopeName }}</span>
      </div>

      <div class="search-body">
        <div id="global-search-results" ref="list" class="search-results" :role="isMobile ? undefined : 'listbox'" aria-label="Treffer">
          <Message v-if="store.error" severity="error" :closable="false">{{ store.error }}</Message>
          <p v-if="nothingHere" class="nothing-here">{{ nothingHere }}</p>
          <div v-for="section in sections" :key="section.key" class="result-section" role="group" :aria-label="section.label">
            <div class="section-title" aria-hidden="true"><span>{{ section.label }}</span><span class="section-hint">{{ section.hint }}</span></div>
            <div v-for="entry in section.entries" :key="entry.key" class="result-line" :role="isMobile ? undefined : 'presentation'">
              <component
                :is="isMobile ? 'button' : 'div'"
                :id="optionId(entry)"
                :type="isMobile ? 'button' : undefined"
                :role="isMobile ? undefined : 'option'"
                :aria-selected="isMobile ? undefined : entry.key === selected?.key"
                class="result-row"
                :class="{ 'result-row--selected': !isMobile && entry.key === selected?.key }"
                @click="openEntry(entry)"
                @mousemove="selectedKey = entry.key"
              >
                <SearchRow :entry="entry" :query="text" :show-departments="showDepartments" />
              </component>
              <Button v-if="isMobile && entry.type === 'record'" icon="pi pi-ellipsis-h" text rounded severity="secondary" class="more-button" :aria-label="`Vorschau und Aktionen: ${entry.result.title}`" @click="showMobilePreview(entry.result)" />
            </div>
          </div>
        </div>
        <aside v-if="!isMobile && selectedRecord" class="search-side">
          <SearchPreviewPanel :result="selectedRecord" :preview="store.previewOf(selectedRecord)" @open="to => openRecord(selectedRecord!, to)" />
        </aside>
      </div>

      <footer v-if="!isMobile" class="search-keys" aria-hidden="true"><span>↑ ↓ wählen</span><span>Enter öffnen</span><span>Esc schließen</span></footer>
      <span class="sr-only" role="status">{{ announcement }}</span>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { isNavigationFailure, NavigationFailureType, useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'
import { useToast } from 'primevue/usetoast'
import SearchPreviewPanel from '@/components/search/molecules/SearchPreviewPanel.vue'
import SearchScanner from '@/components/search/molecules/SearchScanner.vue'
import SearchRow from '@/components/search/molecules/SearchRow.vue'
import { hasCamera } from '@/composables/useBarcodeScanner'
import { useGlobalSearch } from '@/composables/useGlobalSearch'
import { useMobile } from '@/composables/useMobile'
import { moduleEnabled } from '@/composables/useClientConfiguration'
import { useScannerKeys } from '@/composables/useScannerKeys'
import { useAuthStore } from '@/stores/auth'
import { useDepartmentsStore } from '@/stores/departments'
import { useSearchStore } from '@/stores/search'
import type { SearchDepartment, SearchEntry, SearchResult } from '@/types/search'

const PREVIEW_PAUSE_MS = 120
const MAX_CODE_LENGTH = 100
/** Pages with input that would be lost: a scan shows the hit but does not leave the page. */
const INPUT_PAGES = /\/(create|new|neu|edit|compose|lending|attendance|plan|settings|formulare|antraege|einsaetze\/\d+|vorlagen|serienpruefung|ruecklauf|pruefbericht)(\/|$)/
/** Stocktaking counts what is scanned. */
const OWN_SCANNER = /^\/inventur(\/|$)/

const store = useSearchStore()
const auth = useAuthStore()
const departments = useDepartmentsStore()
const route = useRoute()
const router = useRouter()
const toast = useToast()
const { isMobile } = useMobile(1024)
const { query, text, kind, kinds, sections, selected, selectedKey, waiting, move, restart } = useGlobalSearch()

const input = ref<HTMLInputElement | null>(null)
const list = ref<HTMLElement | null>(null)
const mobilePreview = ref<SearchResult | null>(null)
/** Enter was pressed before the answer arrived: open the first hit as soon as it is there. */
const openWhenReady = ref(false)
const cameraAvailable = hasCamera()
const scanning = ref(false)
const lookingUp = ref(false)
const scannedCode = ref('')

const visible = computed({
  get: () => store.visible,
  set: (value: boolean) => { if (!value) store.close() },
})
const chips = computed(() => [{ kind: '', label: 'Alle' }, ...kinds.value])
const selectedRecord = computed(() => (selected.value?.type === 'record' ? selected.value.result : null))
const showDepartments = computed(() => departments.isAllDepartments && departments.departments.length > 1)
const scopeName = computed(() => {
  if (!departments.departments.length) return ''
  return departments.activeDepartment?.name ?? 'Alle Abteilungen'
})
const optionId = (entry: SearchEntry) => `search-option-${entry.key.replace(/[^\w-]/g, '-')}`

const nothingHere = computed(() => {
  if (!text.value || waiting.value || store.error || store.response?.groups.length) return ''
  if (text.value === scannedCode.value && !sections.value.length) return `Kein Eintrag, den du sehen darfst, hat den Code „${text.value}“.`
  if (store.response?.other_departments.results.length) return `Nichts gefunden in „${scopeName.value}“.`
  return sections.value.length
    ? ''
    : 'Nichts gefunden. Versuche einen Teil des Namens oder die Inventarnummer. Die Suche zeigt nur, was du sehen darfst.'
})
const announcement = computed(() => {
  if (!text.value || waiting.value) return ''
  if (nothingHere.value) return nothingHere.value
  return sections.value.map(section => `${section.label}: ${section.entries.length}`).join(', ')
})

function onShow() {
  input.value?.focus()
}

function clear() {
  query.value = ''
  input.value?.focus()
}

/**
 * Switches together with the page. Any earlier, the page being left would reload in the
 * new department and could navigate elsewhere instead of to the record.
 */
function switchOnArrival(department: SearchDepartment) {
  const stop = router.afterEach((_to, _from, failure) => {
    stop()
    if (failure && !isNavigationFailure(failure, NavigationFailureType.duplicated)) return
    departments.setActiveDepartment(department.id)
    toast.add({ severity: 'info', summary: 'Abteilung gewechselt', detail: `Du arbeitest jetzt in „${department.name}“.`, life: 6000 })
  })
}

function openRecord(result: SearchResult, to: string) {
  store.remember(result)
  store.close()
  if (result.open_in) switchOnArrival(result.open_in)
  void router.push(to)
}

function openEntry(entry: SearchEntry) {
  if (entry.type === 'record') {
    openRecord(entry.result, entry.result.to)
    return
  }
  store.close()
  void router.push(entry.shortcut.to)
}

/** "Stück finden" is made for scanning: it also knows retired pieces and offers checks and issuing. */
const canFindEquipment = () => moduleEnabled('equipment') && auth.hasPerm('equipment.view_asset')
function findEquipment(code: string) {
  store.close()
  void router.push({ name: 'equipment-find', query: { code } })
}

let lookup = 0
/** One hit opens at once; none or several are shown in the window. */
async function openCode(input: string, fromWindow: boolean) {
  const code = input.trim().slice(0, MAX_CODE_LENGTH)
  if (!code) return
  // Several pieces in a row are checked there: a scan must not lead away.
  if (!fromWindow && route.name === 'equipment-find') { findEquipment(code); return }
  const current = ++lookup
  lookingUp.value = true
  const results = await store.findByCode(code)
  if (current !== lookup) return
  lookingUp.value = false
  // Closed, or opened by hand, in the meantime.
  if (store.visible !== fromWindow) return
  scanning.value = false
  const only = results?.length === 1 ? results[0] : undefined
  const mayLeave = fromWindow || !INPUT_PAGES.test(route.path)
  if (only?.kind === 'asset' && mayLeave && canFindEquipment()) {
    findEquipment(code)
    return
  }
  if (only && mayLeave) {
    openRecord(only, only.to)
    return
  }
  if (results?.length === 0 && mayLeave && canFindEquipment()) {
    findEquipment(code)
    return
  }
  scannedCode.value = code
  if (fromWindow) query.value = code
  else store.open(code)
}
const onCameraCode = (code: string) => void openCode(code, true)

async function stopScanning() {
  lookup++
  lookingUp.value = false
  scanning.value = false
  await nextTick()
  input.value?.focus()
}

useScannerKeys(
  code => void openCode(code, false),
  () => !store.visible && !OWN_SCANNER.test(route.path) && !document.querySelector('[role="dialog"][aria-modal="true"], [role="alertdialog"]'),
)

function showMobilePreview(result: SearchResult) {
  mobilePreview.value = result
  void store.fetchPreview(result)
}

function onKeydown(event: KeyboardEvent) {
  // An umlaut or accent is still being composed.
  if (event.isComposing) return
  if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
    event.preventDefault()
    move(event.key === 'ArrowDown' ? 1 : -1)
    return
  }
  if (event.key !== 'Enter') return
  event.preventDefault()
  if (waiting.value && !selectedKey.value) openWhenReady.value = true
  else if (selected.value) openEntry(selected.value)
}

watch(text, () => { openWhenReady.value = false })
watch(waiting, (value) => {
  if (value || !openWhenReady.value) return
  openWhenReady.value = false
  // A hand scanner types into the field: a code on several records needs a choice.
  const sameCode = sections.value.flatMap(section => section.entries).filter(entry => entry.type === 'record' && entry.result.exact_code)
  if (sameCode.length > 1) return
  if (selected.value) openEntry(selected.value)
})
watch(selectedKey, async (key) => {
  if (!key || isMobile.value) return
  await nextTick()
  list.value?.querySelector('[aria-selected="true"]')?.scrollIntoView({ block: 'nearest' })
})

let previewTimer: ReturnType<typeof setTimeout> | undefined
watch(selectedRecord, (result) => {
  clearTimeout(previewTimer)
  if (!result || isMobile.value || !store.visible) return
  previewTimer = setTimeout(() => void store.fetchPreview(result), PREVIEW_PAUSE_MS)
})
watch(() => store.visible, (isVisible) => {
  clearTimeout(previewTimer)
  mobilePreview.value = null
  openWhenReady.value = false
  scanning.value = false
  if (!isVisible) scannedCode.value = ''
  restart(store.startQuery)
})
onBeforeUnmount(() => clearTimeout(previewTimer))
</script>

<style>
/* The dialog is teleported to the body, so its frame cannot be scoped. */
.global-search.p-dialog { width: min(900px, calc(100vw - 2rem)); height: min(680px, calc(100dvh - 7rem)); margin-top: 5rem; overflow: hidden; }
.global-search--mobile.p-dialog { width: 100vw; height: 100dvh; max-height: none; margin: 0; border: 0; border-radius: 0; }
.global-search .global-search__content { display: flex; flex: 1; flex-direction: column; min-height: 0; padding: 0; overflow: hidden; border-radius: inherit; }
</style>
<style scoped>
.search-bar { display: flex; align-items: center; gap: var(--jf-space-1); flex: none; min-height: 64px; padding: 0 var(--jf-space-1) 0 var(--jf-space-2); border-bottom: 1px solid var(--jf-color-border); }
.search-bar > .pi { color: var(--jf-color-text-muted); font-size: 1.125rem; }
.search-bar input { flex: 1; min-width: 0; height: 48px; padding: 0 var(--jf-space-1); border: 0; outline: 0; background: transparent; color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-lg); }
.search-bar:focus-within { box-shadow: inset 0 -2px 0 var(--jf-color-primary); }
.search-bar :deep(.p-button) { min-width: var(--jf-touch-target); min-height: var(--jf-touch-target); }
.search-scope { display: flex; align-items: center; justify-content: space-between; flex: none; flex-wrap: wrap; gap: var(--jf-space-1) var(--jf-space-2); padding: var(--jf-space-1) var(--jf-space-2); border-bottom: 1px solid var(--jf-color-border); }
.kind-chips { display: flex; gap: var(--jf-space-1); overflow-x: auto; scrollbar-width: none; }
/* Many areas: a mouse cannot swipe the row, so it wraps on large screens. */
@media (min-width: 1024px) { .kind-chips { flex-wrap: wrap; } }
.kind-chips button { flex: none; min-height: 36px; padding: 0 var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: 999px; background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); cursor: pointer; }
.kind-chips button[aria-pressed="true"] { border-color: var(--jf-color-text); background: var(--jf-color-text); color: var(--jf-color-card); }
.kind-chips button:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.scope-name { display: inline-flex; align-items: center; gap: var(--jf-space-0-5); color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.search-body { display: flex; flex: 1; min-height: 0; }
.search-results { flex: 1; min-width: 0; padding: var(--jf-space-1); overflow-y: auto; overscroll-behavior: contain; }
.section-title { display: flex; justify-content: space-between; gap: var(--jf-space-1); padding: var(--jf-space-1-5) var(--jf-space-1-5) var(--jf-space-0-5); color: var(--jf-color-text-muted); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); }
.section-hint { font-weight: var(--jf-weight-medium); }
.result-section + .result-section { margin-top: var(--jf-space-1); }
.result-line { display: flex; align-items: center; }
.result-row { display: flex; align-items: center; flex: 1; gap: var(--jf-space-1-5); min-width: 0; min-height: 52px; padding: var(--jf-space-0-5) var(--jf-space-1-5); border: 0; border-radius: var(--jf-radius-md); background: transparent; color: var(--jf-color-text); font: inherit; text-align: left; cursor: pointer; }
.result-row--selected { background: var(--jf-color-selected); box-shadow: inset 3px 0 0 var(--jf-color-primary); }
.result-row:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.more-button { flex: none; width: var(--jf-touch-target); height: var(--jf-touch-target); }
.nothing-here { margin: 0; padding: var(--jf-space-2) var(--jf-space-1-5); color: var(--jf-color-text-muted); }
.search-side { flex: none; width: 320px; padding: var(--jf-space-2); overflow-y: auto; border-left: 1px solid var(--jf-color-border); background: var(--jf-color-ground); }
.search-keys { display: flex; flex: none; gap: var(--jf-space-2); padding: var(--jf-space-1) var(--jf-space-2); border-top: 1px solid var(--jf-color-border); color: var(--jf-color-text-muted); font-size: var(--jf-text-xs); }
.mobile-preview { display: flex; flex-direction: column; gap: var(--jf-space-1); padding: var(--jf-space-1) var(--jf-space-2) var(--jf-space-3); overflow-y: auto; }
.back-button { align-self: flex-start; min-height: var(--jf-touch-target); padding-left: 0; }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
@media (max-width: 1023px) {
  .kind-chips button { min-height: var(--jf-touch-target); }
  .result-row { flex-wrap: wrap; }
  .search-scope { flex-direction: column; align-items: stretch; }
}
</style>
