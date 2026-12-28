<template>
  <div class="page">
    <OverviewHeader eyebrow="Werkstätten" :title="`Serienprüfung: ${store.type?.name ?? ''}`" :subtitle="subtitle">
      <template #actions><Button label="Zurück" icon="pi pi-angle-left" severity="secondary" outlined @click="leave" /></template>
    </OverviewHeader>
    <StateView v-if="store.loading" kind="loading" />
    <StateView v-else-if="store.loadError" :kind="stateForError(store.loadError)" @retry="load" />
    <StateView v-else-if="!store.rows.length" kind="empty" title="Keine Stücke gewählt" message="Wähle die Stücke in einer Werkstatt oder im Bestand aus." />
    <form v-else class="page" @submit.prevent="save()">
      <p v-if="store.skipped" class="muted">{{ store.skipped }} Stücke kennen diese Prüfart nicht oder du darfst sie nicht prüfen. Sie fehlen hier.</p>

      <section v-if="isMobile && row" class="card" aria-labelledby="piece-title">
        <div class="between">
          <Button icon="pi pi-angle-left" severity="secondary" outlined aria-label="Vorheriges Stück" :disabled="index === 0" @click="index--" />
          <div class="piece"><h2 id="piece-title">{{ assetLabel(row.asset) }}</h2><span class="muted">{{ index + 1 }} von {{ store.rows.length }} · {{ row.asset.place_label }}</span></div>
          <Button icon="pi pi-angle-right" severity="secondary" outlined aria-label="Nächstes Stück" :disabled="index === store.rows.length - 1" @click="index++" />
        </div>
        <ul class="points">
          <li v-for="point in store.checklist" :key="point.position">
            <span><strong>{{ point.label }}</strong><span class="muted">{{ limits(point) }}</span></span>
            <CheckPointInput v-model="row.values[point.position]" :point="point" :label="point.label" :disabled="row.saved" />
          </li>
        </ul>
        <SegmentedControl v-if="!required.length && !row.saved" v-model="row.manual" :options="MANUAL" label="Ergebnis" />
        <SerialResultBadge :result="store.resultOf(row)" :saved="row.saved" />
        <p v-for="text in failures(row, store.checklist)" :key="text" class="late">{{ text }}</p>
        <p v-if="row.error" class="late" role="alert">{{ row.error }}</p>
        <label v-if="store.resultOf(row) === 'failed' && !row.saved" class="check"><Checkbox v-model="block" binary input-id="block-one" /> Sperren und Reparatur beauftragen</label>
        <Button type="button" :label="nextLabel" icon="pi pi-check" :disabled="row.saved || store.resultOf(row) === 'open'" :loading="store.saving" @click="saveOne" />
      </section>

      <section v-else-if="!isMobile" class="card">
        <div class="between">
          <p class="muted">Die Eingabetaste springt zum nächsten Stück. Das Ergebnis ergibt sich aus den Werten.</p>
          <Button v-if="hasChecks" type="button" label="Offene Sichtpunkte auf Ja setzen" severity="secondary" outlined @click="store.answerOpen()" />
        </div>
        <div class="scroll">
          <table ref="table">
            <thead><tr>
              <th scope="col">Stück</th>
              <th v-for="point in store.checklist" :key="point.position" scope="col">{{ point.label }}<span class="limit">{{ limits(point) }}</span></th>
              <th scope="col">Ergebnis</th>
            </tr></thead>
            <tbody>
              <tr v-for="(entry, line) in store.rows" :key="entry.asset.id">
                <th scope="row">{{ assetLabel(entry.asset) }}<span class="limit">{{ entry.asset.place_label }}</span></th>
                <td v-for="(point, column) in store.checklist" :key="point.position" :data-cell="`${line}-${column}`" @keydown.enter.prevent="jump(line + 1, column)">
                  <CheckPointInput v-model="entry.values[point.position]" :point="point" :label="`${point.label}, ${assetLabel(entry.asset)}`" :disabled="entry.saved" />
                </td>
                <td>
                  <SegmentedControl v-if="!required.length && !entry.saved" v-model="entry.manual" :options="MANUAL" :label="`Ergebnis ${assetLabel(entry.asset)}`" />
                  <SerialResultBadge v-else :result="store.resultOf(entry)" :saved="entry.saved" />
                  <span v-if="entry.error" class="late">{{ entry.error }}</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <div class="foot">
        <section v-if="failed.length && !isMobile" class="card" aria-labelledby="failed-title">
          <h2 id="failed-title">Mängel</h2>
          <div v-for="entry in failed" :key="entry.asset.id" class="failure">
            <span><strong>{{ assetLabel(entry.asset) }}</strong><template v-if="failures(entry, store.checklist).length">: {{ failures(entry, store.checklist).join('; ') }}</template></span>
            <InputText v-model="entry.notes" maxlength="200" placeholder="Bemerkung" :aria-label="`Bemerkung zu ${assetLabel(entry.asset)}`" />
          </div>
          <label class="check"><Checkbox v-model="block" binary input-id="block-all" /> Sperren und Reparatur beauftragen</label>
        </section>
        <section class="card" aria-labelledby="save-title">
          <h2 id="save-title">Speichern</h2>
          <label class="field">Prüfdatum<InputText v-model="date" type="date" required :max="today" /></label>
          <p class="muted" aria-live="polite">{{ summary }}</p>
          <p v-if="store.error" class="late" role="alert">{{ store.error }}</p>
          <Button v-if="!isMobile" type="submit" :label="store.pending.length ? `${store.pending.length} ${store.pending.length === 1 ? 'Ergebnis' : 'Ergebnisse'} speichern` : 'Noch nichts zu speichern'" :disabled="!store.pending.length" :loading="store.saving" />
        </section>
      </div>
    </form>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { onBeforeRouteLeave, useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import InputText from 'primevue/inputtext'
import { useToast } from 'primevue/usetoast'
import SegmentedControl, { type SegmentedOption } from '@/components/common/SegmentedControl.vue'
import StateView, { stateForError } from '@/components/common/StateView.vue'
import SerialResultBadge from '@/components/equipment/atoms/SerialResultBadge.vue'
import CheckPointInput from '@/components/equipment/molecules/CheckPointInput.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import { useMobile } from '@/composables/useMobile'
import { askConfirmation } from '@/utils/confirmation'
import { useSerialInspectionStore } from '@/stores/serialInspection'
import { toIsoDate } from '@/utils/calendarLayout'
import { requiredPoints } from '@/utils/inspectionChecks'
import { failures, limits, type SerialResult } from '@/utils/serialInspection'
import { assetLabel, pieces } from '@/utils/workPackages'

const route = useRoute()
const router = useRouter()
const toast = useToast()
const { isMobile } = useMobile()
const store = useSerialInspectionStore()
const today = toIsoDate(new Date())
const date = ref(today)
const block = ref(true)
const index = ref(0)
const table = ref<HTMLTableElement | null>(null)
const MANUAL: SegmentedOption<SerialResult>[] = [{ value: 'open', label: 'Offen' }, { value: 'passed', label: 'Bestanden' }, { value: 'failed', label: 'Mängel' }]

const row = computed(() => store.rows[index.value] ?? null)
const required = computed(() => requiredPoints(store.checklist))
const hasChecks = computed(() => store.checklist.some((point) => point.kind === 'boolean'))
const failed = computed(() => store.rows.filter((entry) => !entry.saved && store.resultOf(entry) === 'failed'))
const openPoints = computed(() => (row.value ? required.value.filter((point) => [undefined, ''].includes(row.value!.values[point.position] as string | undefined)).length : 0))
const nextLabel = computed(() => (row.value?.saved ? 'Gespeichert' : openPoints.value ? `Noch ${openPoints.value} ${openPoints.value === 1 ? 'Punkt' : 'Punkte'} offen` : 'Speichern und weiter'))
const subtitle = computed(() => (store.rows.length ? `${pieces(store.rows.length)}, ${store.rows[0]!.asset.group.name}` : ''))
const summary = computed(() => {
  const count = (result: SerialResult) => store.rows.filter((entry) => store.resultOf(entry) === result).length
  return `${count('passed')} bestanden, ${count('failed')} nicht bestanden, ${count('open')} noch offen.`
})

const ids = () => String(route.query.stuecke ?? '').split(',').map(Number).filter(Boolean)
const load = () => store.open(ids(), String(route.query.art ?? ''))

function jump(line: number, column: number) {
  const cell = table.value?.querySelector<HTMLElement>(`[data-cell="${line}-${column}"] :is(input, button)`)
  if (cell) return cell.focus()
  table.value?.querySelector<HTMLElement>(`[data-cell="0-${column + 1}"] :is(input, button)`)?.focus()
}
async function save(only = undefined as (typeof store.rows)[number] | undefined) {
  const saved = await store.save(date.value, block.value, only)
  if (!saved) return false
  if (saved.passed + saved.failed) toast.add({ severity: saved.failed ? 'warn' : 'success', summary: `${saved.passed} bestanden, ${saved.failed} nicht bestanden`, life: 3000 })
  return true
}
async function saveOne() {
  if (!row.value || !(await save(row.value)) || !row.value.saved) return
  const next = store.rows.findIndex((entry) => !entry.saved)
  if (next >= 0) index.value = next
}
function leave() {
  const shop = Number(route.query.werkstatt)
  void router.push(shop ? { name: 'workshop-board', params: { id: shop } } : { name: 'equipment-due' })
}
onBeforeRouteLeave(() => !store.rows.some((entry) => !entry.saved && Object.keys(entry.values).length) || askConfirmation({ header: 'Seite verlassen?', message: 'Nicht gespeicherte Werte gehen dabei verloren.', acceptLabel: 'Verwerfen', rejectLabel: 'Weiter bearbeiten', danger: true }))
onMounted(load)
</script>

<style scoped>
.page { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-2); }
.card { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-1-5); align-content: start; padding: 1.25rem; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
h2 { margin: 0; font-size: var(--jf-text-lg); }
.muted, .limit { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); font-weight: 400; }
.limit { display: block; }
.late { margin: 0; color: var(--jf-color-danger); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.between { display: flex; align-items: center; justify-content: space-between; gap: var(--jf-space-1-5); }
.piece { display: grid; text-align: center; min-width: 0; }
.points { list-style: none; margin: 0; padding: 0; }
.points li { display: flex; align-items: center; justify-content: space-between; gap: var(--jf-space-1-5); min-height: 4.5rem; border-top: 1px solid var(--jf-color-border); }
.points li > span { display: grid; min-width: 0; }
.scroll { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; font-size: var(--jf-text-sm); }
th, td { padding: var(--jf-space-1) var(--jf-space-1-5); border-top: 1px solid var(--jf-color-border); text-align: left; vertical-align: middle; }
thead th { border-top: 0; background: var(--jf-color-ground); vertical-align: top; }
.foot { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(20rem, 100%), 1fr)); gap: var(--jf-space-2); align-items: start; }
.failure { display: grid; gap: var(--jf-space-1); padding: var(--jf-space-1-5); border-radius: var(--jf-radius-md); background: var(--jf-color-danger-surface); font-size: var(--jf-text-sm); }
.check { display: flex; align-items: center; gap: var(--jf-space-1); min-height: var(--jf-touch-target); font-size: var(--jf-text-sm); }
.field { display: grid; gap: var(--jf-space-0-5); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
</style>
