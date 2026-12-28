<template>
  <article class="asset" :aria-labelledby="`asset-${asset.id}-title`">
    <header class="asset__head">
      <div class="asset__ids">
        <span class="mono">{{ [asset.group.code, asset.number].filter(Boolean).join('-') }}<template v-if="asset.barcode"> · {{ asset.barcode }}</template></span>
        <h2 :id="`asset-${asset.id}-title`">{{ asset.name }}</h2>
        <span v-if="subtitle" class="muted">{{ subtitle }}</span>
      </div>
      <StatusBadge :label="asset.status_display" :severity="statusSeverity[asset.status]" />
    </header>

    <p v-if="asset.status === 'retired'" class="retired" role="note">
      <i class="pi pi-inbox" aria-hidden="true"></i>
      <span>
        Ausgesondert<template v-if="asset.retired_at"> am {{ formatDay(asset.retired_at) }}</template><template v-if="asset.retired_reason"> · {{ asset.retired_reason }}</template>.
        Nur noch im Verlauf sichtbar – keine Prüffristen.
      </span>
    </p>

    <p v-if="asset.bundle" class="bundle" role="note">
      <i class="pi pi-link" aria-hidden="true"></i>
      <span>Teil des Sets <strong>{{ asset.bundle.name }}</strong> ({{ asset.bundle.count }} Stücke) – wird zusammen ausgegeben.</span>
      <button type="button" class="text-link" @click="setOpen = true">Set öffnen</button>
    </p>
    <AssetSetDialog v-if="setOpen && asset.bundle" v-model:visible="setOpen" :set-id="asset.bundle.id" />

    <div class="asset__where">
      <div class="tile">
        <span class="tile__label">{{ asset.group.kind === 'vehicle' ? 'Fahrzeug' : 'Standort' }}</span>
        <span class="tile__value">{{ placeValue }}</span>
        <span v-if="placeNote" class="tile__note">{{ placeNote }}</span>
      </div>
      <div class="tile">
        <span class="tile__label">{{ asset.group.kind === 'vehicle' ? 'Beladen mit' : 'Trägt' }}</span>
        <template v-if="asset.group.kind === 'vehicle'">
          <span class="tile__value">{{ asset.loaded_count }} Stück</span>
        </template>
        <template v-else-if="asset.member">
          <RouterLink class="tile__value tile__link" :to="{ name: 'member-detail', params: { id: asset.member.id } }">{{ asset.member.name }}</RouterLink>
          <span v-if="asset.assigned_since" class="tile__note">seit {{ formatDay(asset.assigned_since) }}</span>
        </template>
        <span v-else class="tile__value tile__value--muted">niemand</span>
      </div>
    </div>

    <div v-if="$slots.actions" class="asset__actions"><slot name="actions" /></div>

    <section class="asset__block" aria-label="Prüffristen">
      <h3>Prüffristen</h3>
      <ul v-if="asset.schedules.length" class="rows">
        <li v-for="schedule in asset.schedules" :key="schedule.id" class="rows__item">
          <span class="rows__text">
            <span class="rows__title">{{ schedule.title }}</span>
            <span class="rows__meta">
              {{ schedule.last_date ? `zuletzt ${formatDay(schedule.last_date)}` : 'noch nicht geprüft' }}<template v-if="schedule.interval"> · alle {{ schedule.interval }}</template>
            </span>
          </span>
          <DueBadge :date="schedule.due_date" :bucket="schedule.bucket" />
        </li>
      </ul>
      <p v-else class="muted">Keine offene Prüffrist.</p>
      <div v-if="asset.max_washes" class="wash" role="group" :aria-label="`${asset.wash_count ?? 0} von ${asset.max_washes} Wäschen`">
        <span>Wäschen</span>
        <span class="wash__bar"><span :style="{ width: `${Math.min(100, ((asset.wash_count ?? 0) / asset.max_washes) * 100)}%` }"></span></span>
        <span>{{ asset.wash_count ?? 0 }} von {{ asset.max_washes }}</span>
      </div>
      <p v-if="asset.retire_by" class="muted">Aussonderung spätestens {{ formatDay(asset.retire_by) }}</p>
    </section>

    <section v-if="asset.inspections.length" class="asset__block" aria-label="Verlauf">
      <h3>Verlauf</h3>
      <ol class="timeline">
        <li v-for="entry in visibleHistory" :key="entry.id" :class="`timeline__item timeline__item--${entry.result}`">
          <span class="timeline__dot" aria-hidden="true"><i :class="resultIcon[entry.result]"></i></span>
          <span class="timeline__text">
            <button type="button" class="entry-open" :aria-label="`${entry.title || entry.code || entry.kind_display} vom ${formatDay(entry.date)} öffnen`" @click="openEntry = entry.id">
              <span class="rows__title">{{ entry.title || entry.code || entry.kind_display }}</span>
              <span v-if="entry.attachment_count || entry.report" class="clip" :title="`${(entry.attachment_count ?? 0) + (entry.report ? 1 : 0)} Dokument(e)`">
                <i class="pi pi-paperclip" aria-hidden="true"></i>{{ (entry.attachment_count ?? 0) + (entry.report ? 1 : 0) }}
              </span>
              <i class="pi pi-angle-right entry-open__arrow" aria-hidden="true"></i>
            </button>
            <span class="rows__meta">
              {{ formatDay(entry.date) }} · {{ entry.result === 'planned' ? 'geplant' : entry.result_display }}<template v-if="entry.performed_by"> · {{ entry.performed_by }}</template><template v-if="entry.place"> · {{ entry.place }}</template>
            </span>
            <span v-if="entry.notes" class="rows__meta">{{ entry.notes }}</span>
            <span v-if="entry.measurements?.length" class="measures">
              <span v-for="m in entry.measurements" :key="m.position" class="measure" :class="{ 'measure--bad': m.ok === false }">
                <i v-if="m.ok === false" class="pi pi-exclamation-triangle" aria-label="außerhalb des Solls"></i>
                {{ m.label }}: {{ measureValue(m) }}
              </span>
            </span>
          </span>
        </li>
      </ol>
      <button v-if="asset.inspections.length > historyLimit" type="button" class="text-link" @click="historyLimit = asset.inspections.length">
        Alle {{ asset.inspections.length }} Einträge zeigen
      </button>
    </section>

    <FillLog v-if="isCylinder" :asset="asset" />

    <section v-if="asset.allocation_log?.length" class="asset__block" aria-labelledby="allocation-title">
      <h3 id="allocation-title">Zuteilungen</h3>
      <ol class="alloc">
        <li v-for="entry in visibleAllocations" :key="entry.id" class="alloc__item">
          <i :class="entry.kind === 'assign' ? 'pi pi-arrow-right alloc__icon--in' : entry.kind === 'return' ? 'pi pi-arrow-left alloc__icon--out' : 'pi pi-circle-fill alloc__icon--other'" aria-hidden="true"></i>
          <span class="alloc__text">
            <span class="rows__title">{{ entry.kind === 'assign' ? 'Ausgegeben an' : entry.kind === 'return' ? 'Zurück von' : entry.category || 'Eintrag' }} {{ entry.text }}</span>
            <span class="rows__meta">{{ entry.date ? formatDay(entry.date) : 'ohne Datum' }}<template v-if="entry.hdz"> · {{ entry.hdz }}</template><template v-if="entry.info && !entry.info.endsWith(entry.text)"> · {{ entry.info }}</template></span>
          </span>
        </li>
      </ol>
      <button v-if="asset.allocation_log.length > allocationLimit" type="button" class="text-link" @click="allocationLimit = asset.allocation_log.length">
        Alle {{ asset.allocation_log.length }} Zuteilungen zeigen
      </button>
    </section>

    <section class="asset__block" aria-label="Dokumente am Stück">
      <h3>Dokumente am Stück</h3>
      <FileList
        :files="files"
        :base-path="`/equipment/assets/${asset.id}/attachments/`"
        :can-edit="asset.may?.change ?? false"
        :busy="filesBusy"
        empty-text="Keine – z. B. Kaufbeleg, Konformitätserklärung, Foto."
        @upload="uploadFiles"
        @remove="removeFile"
      />
    </section>

    <InspectionDetailDialog v-if="openEntry" :visible="!!openEntry" :inspection-id="openEntry" @update:visible="openEntry = $event ? openEntry : null" />

    <dl class="asset__facts">
      <template v-for="fact in facts" :key="fact.label">
        <dt>{{ fact.label }}</dt>
        <dd>
          <RouterLink v-if="fact.contact && mayViewContacts" :to="{ name: 'contacts', query: { id: String(fact.contact) } }">{{ fact.value }}</RouterLink>
          <template v-else>{{ fact.value }}</template>
        </dd>
      </template>
    </dl>
    <p v-if="asset.notes" class="asset__notes">{{ asset.notes }}</p>
  </article>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import { useToast } from 'primevue/usetoast'
import StatusBadge from '@/components/common/StatusBadge.vue'
import FillLog from '@/components/equipment/organisms/FillLog.vue'
import DueBadge from '@/components/equipment/DueBadge.vue'
import FileList from '@/components/equipment/FileList.vue'
import InspectionDetailDialog from '@/components/equipment/InspectionDetailDialog.vue'
import AssetSetDialog from '@/components/equipment/AssetSetDialog.vue'
import { equipmentApi } from '@/api/equipment'
import { useAuthStore } from '@/stores/auth'
import type { AssetDetail, FileRow, InspectionResult, Measurement } from '@/types/equipment'
import { getApiErrorMessage } from '@/utils/apiError'
import { formatDay, statusSeverity } from '@/utils/equipmentDue'

const props = defineProps<{ asset: AssetDetail }>()
const isCylinder = computed(() => props.asset.group.kind !== 'vehicle' && /flasche/i.test(props.asset.name))
const auth = useAuthStore()
const mayViewContacts = computed(() => auth.hasPerm('contacts.view_contact'))
const setOpen = ref(false)
const historyLimit = ref(6)

const subtitle = computed(() =>
  [props.asset.model || props.asset.manufacturer, props.asset.size && `Größe ${props.asset.size}`, props.asset.plate].filter(Boolean).join(' · ')
)
const placeValue = computed(() => {
  const a = props.asset
  if (a.group.kind === 'vehicle') return [a.name, a.plate].filter(Boolean).join(' · ')
  if (a.vehicle) return a.vehicle.name
  return a.location || (a.member ? 'bei der Person' : 'nicht hinterlegt')
})
const placeNote = computed(() => {
  const a = props.asset
  if (a.vehicle) return [a.vehicle.plate, a.compartment && `Geräteraum ${a.compartment}`].filter(Boolean).join(' · ')
  return a.vehicle === null && a.location && a.compartment ? `Geräteraum ${a.compartment}` : ''
})
const visibleHistory = computed(() => props.asset.inspections.slice(0, historyLimit.value))
const allocationLimit = ref(5)
const visibleAllocations = computed(() => (props.asset.allocation_log ?? []).slice(0, allocationLimit.value))
const openEntry = ref<number | null>(null)

// Dokumente am Stück (MPF <G>_DOKU an <G>_STAMM)
const toast = useToast()
const files = ref<FileRow[]>([])
const filesBusy = ref(false)
watch(
  () => props.asset.id,
  async (id) => {
    files.value = []
    try {
      files.value = (await equipmentApi.assetFiles(id)).data
    } catch {
      files.value = []
    }
  },
  { immediate: true }
)
async function uploadFiles(picked: File[]) {
  filesBusy.value = true
  try {
    files.value = (await equipmentApi.uploadAssetFiles(props.asset.id, picked)).data.attachments
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht hochgeladen', detail: getApiErrorMessage(error, 'Format oder Größe prüfen.'), life: 8000 })
  } finally {
    filesBusy.value = false
  }
}
async function removeFile(file: FileRow) {
  try {
    files.value = (await equipmentApi.removeAssetFile(props.asset.id, file.id)).data.attachments
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht entfernt', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 8000 })
  }
}
function measureValue(m: Measurement) {
  if (m.value === null || m.value === '') return '–'
  if (m.kind === 'boolean') return m.value === true || m.value === 'true' ? 'ja' : 'nein'
  return `${String(m.value).replace('.', ',')}${m.unit ? ` ${m.unit}` : ''}`
}
const resultIcon: Record<InspectionResult, string> = {
  passed: 'pi pi-check',
  failed: 'pi pi-times',
  planned: 'pi pi-calendar',
}
const facts = computed(() => {
  const a = props.asset
  return [
    { label: 'Gerätegruppe', value: a.group.name },
    { label: 'Kategorie', value: a.category },
    { label: 'Hersteller', value: a.manufacturer_contact?.name || a.manufacturer, contact: a.manufacturer_contact?.id },
    { label: 'Lieferant', value: a.supplier_contact?.name ?? '', contact: a.supplier_contact?.id },
    { label: 'Seriennummer', value: a.serial_number },
    { label: 'Inventarnummer', value: a.inventory_number },
    { label: 'Baujahr', value: a.built_year ? String(a.built_year) : '' },
    { label: 'In Dienst seit', value: a.in_service_since ? formatDay(a.in_service_since) : '' },
    { label: 'Zustand', value: a.condition },
    // Zusatzangaben ohne eigene Seite (z. B. Medizinprodukt); Fahrzeugdaten stehen in der Fahrzeugakte
    ...(a.group.kind === 'vehicle' ? [] : (a.vehicle_fields ?? []).map((spec) => ({ label: spec.label, value: String(a.details?.[spec.key] ?? ''), contact: undefined }))),
  ].filter((fact) => fact.value)
})
</script>

<style scoped>
.asset { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-2); }
.asset > * { min-width: 0; }
.asset__head { display: flex; align-items: flex-start; justify-content: space-between; gap: var(--jf-space-1-5); }
.asset__ids { display: grid; gap: 2px; min-width: 0; }
.asset__ids h2 { margin: 0; font-size: var(--jf-text-xl); line-height: 1.25; }
.mono { font-family: ui-monospace, Consolas, monospace; font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.bundle { margin: 0; display: flex; flex-wrap: wrap; gap: var(--jf-space-1); align-items: baseline; padding: var(--jf-space-1) var(--jf-space-1-5); border-radius: var(--jf-radius-md); background: var(--jf-color-selected); font-size: var(--jf-text-sm); }
.bundle .text-link { border: 0; background: none; padding: 0; color: var(--jf-color-primary); font: inherit; text-decoration: underline; cursor: pointer; }
.retired { margin: 0; display: flex; gap: var(--jf-space-1); align-items: baseline; padding: var(--jf-space-1) var(--jf-space-1-5); border-radius: var(--jf-radius-md); background: var(--jf-color-ground); color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.asset__where { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--jf-space-1); }
.tile { display: grid; gap: 2px; align-content: start; padding: var(--jf-space-1-5); border-radius: var(--jf-radius-lg); background: var(--jf-color-ground); min-width: 0; }
.tile__label { font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); letter-spacing: 0.06em; text-transform: uppercase; color: var(--jf-color-text-muted); }
.tile__value { font-size: var(--jf-text-lg); font-weight: var(--jf-weight-bold); overflow-wrap: anywhere; color: var(--jf-color-text); }
.tile__value--muted { color: var(--jf-color-text-muted); font-weight: var(--jf-weight-medium); }
.tile__link { text-decoration: none; }
.tile__link:hover { text-decoration: underline; }
.tile__note { font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
.asset__block { display: grid; gap: var(--jf-space-1); }
.asset__block h3 { margin: 0; font-size: var(--jf-text-md); }
.rows { list-style: none; margin: 0; padding: 0; }
.rows__item { display: flex; align-items: center; justify-content: space-between; gap: var(--jf-space-1); min-height: 3rem; border-bottom: 1px solid var(--jf-color-border); }
.rows__item:last-child { border-bottom: 0; }
.rows__text { display: grid; gap: 2px; min-width: 0; }
.rows__title { font-weight: var(--jf-weight-semibold); font-size: var(--jf-text-sm); }
.rows__meta { color: var(--jf-color-text-muted); font-size: var(--jf-text-xs); overflow-wrap: anywhere; }
.wash { display: grid; grid-template-columns: auto 1fr auto; align-items: center; gap: var(--jf-space-1); font-size: var(--jf-text-sm); }
.wash__bar { height: 8px; border-radius: 4px; background: var(--jf-color-border); overflow: hidden; }
.wash__bar span { display: block; height: 100%; background: var(--jf-color-primary); }
.alloc { list-style: none; margin: 0; padding: 0; display: grid; gap: var(--jf-space-1); }
.alloc__item { display: grid; grid-template-columns: 1.25rem 1fr; gap: var(--jf-space-1); align-items: start; }
.alloc__item > i { padding-top: 4px; font-size: 0.8rem; }
.alloc__icon--in { color: var(--jf-color-primary); }
.alloc__icon--out { color: var(--jf-color-text-muted); }
.alloc__icon--other { color: var(--jf-color-border); font-size: 0.5rem !important; }
.alloc__text { display: grid; gap: 2px; min-width: 0; }
.timeline { list-style: none; margin: 0; padding: 0; display: grid; gap: var(--jf-space-1); }
.timeline__item { display: grid; grid-template-columns: 1.75rem 1fr; gap: var(--jf-space-1); align-items: start; }
.timeline__dot { width: 1.75rem; height: 1.75rem; border-radius: 50%; display: inline-flex; align-items: center; justify-content: center; font-size: 0.75rem; background: var(--jf-color-success-surface); color: var(--jf-color-success); }
.timeline__item--failed .timeline__dot { background: var(--jf-color-danger-surface); color: var(--jf-color-danger); }
.timeline__item--planned .timeline__dot { background: var(--jf-color-info-surface); color: var(--jf-color-info); }
.timeline__text { display: grid; gap: 2px; padding-top: 2px; min-width: 0; }
.measures { display: flex; flex-wrap: wrap; gap: 4px; }
.measure { padding: 1px 8px; border-radius: 999px; background: var(--surface-hover); font-size: var(--jf-text-xs); }
.measure--bad { background: var(--jf-color-danger-surface); color: var(--jf-color-danger); }
.entry-open { display: flex; align-items: center; gap: var(--jf-space-1); width: 100%; min-height: 2rem; padding: 0; border: 0; background: none; color: var(--jf-color-text); font: inherit; text-align: left; cursor: pointer; }
.entry-open:hover .rows__title { text-decoration: underline; }
.entry-open:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.entry-open__arrow { margin-left: auto; color: var(--jf-color-text-muted); }
.clip { display: inline-flex; align-items: center; gap: 2px; font-size: var(--jf-text-xs); color: var(--jf-color-primary); }
.text-link { justify-self: start; border: 0; background: none; padding: var(--jf-space-0-5) 0; color: var(--jf-color-primary); font: inherit; font-size: var(--jf-text-sm); cursor: pointer; text-decoration: underline; }
.asset__facts { display: grid; grid-template-columns: max-content 1fr; gap: var(--jf-space-0-5) var(--jf-space-2); margin: 0; font-size: var(--jf-text-sm); }
.asset__facts dt { color: var(--jf-color-text-muted); }
.asset__facts dd { margin: 0; overflow-wrap: anywhere; }
.asset__notes { margin: 0; padding: var(--jf-space-1-5); border-radius: var(--jf-radius-md); background: var(--jf-color-ground); font-size: var(--jf-text-sm); white-space: pre-line; }
.asset__actions { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
</style>
