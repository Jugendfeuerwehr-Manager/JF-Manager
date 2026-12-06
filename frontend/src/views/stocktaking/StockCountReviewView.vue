<template>
  <div class="review">
    <OverviewHeader :title="`Prüfen & buchen · ${count?.title ?? ''}`" subtitle="Abweichungen klären, dann die Inventur buchen">
      <template #meta>
        <RouterLink :to="{ name: 'stocktaking-overview', params: { id: countId } }">‹ Zurück zur Inventur</RouterLink>
      </template>
      <template #actions>
        <Button v-if="isOpen" label="Inventur abbrechen" severity="secondary" text @click="confirmCancel" />
      </template>
    </OverviewHeader>

    <Message v-if="store.error" severity="error" :closable="true" @close="store.error = null">{{ store.error }}</Message>
    <Message v-if="count && !count.can_book" severity="warn" :closable="false">Prüfen und Buchen ist der Inventarverwaltung vorbehalten.</Message>

    <template v-if="count?.can_book">
      <section class="tiles">
        <div class="tile"><span>Gezählt</span><strong>{{ summary.counted }} / {{ summary.positions }}</strong></div>
        <div class="tile"><span>Stimmen</span><strong>{{ summary.matching ?? 0 }}</strong></div>
        <div class="tile"><span>Abweichungen</span><strong class="warn">{{ summary.all_deviations ?? 0 }}</strong></div>
        <div class="tile"><span>Fehlmenge</span><strong class="minus">{{ signed(summary.shortage ?? 0) }} Stück</strong></div>
        <div class="tile"><span>Mehrmenge</span><strong class="plus">{{ signed(summary.surplus ?? 0) }} Stück</strong></div>
      </section>

      <div class="toolbar">
        <h2>Abweichungen klären</h2>
        <div class="filters" role="group" aria-label="Filter">
          <button v-for="option in filters" :key="option.value" type="button" :aria-pressed="filter === option.value" @click="filter = option.value">{{ option.label }}</button>
        </div>
      </div>

      <div class="table-wrap">
        <table>
          <thead>
            <tr><th>Position</th><th class="num">Soll</th><th class="num">Gezählt</th><th class="num">Differenz</th><th>Grund / Lösung</th></tr>
          </thead>
          <tbody>
            <tr v-for="row in rows" :key="row.key">
              <td>
                <strong>{{ row.item_name }}{{ row.variant_label ? ` · ${row.variant_label}` : '' }}</strong>
                <small>{{ row.location_name }}{{ row.counted_by_name ? ` · gezählt von ${row.counted_by_name}` : '' }}</small>
              </td>
              <td class="num">{{ row.expected }}</td>
              <td class="num">{{ row.counted ?? 'offen' }}</td>
              <td class="num" :class="(row.difference ?? 0) < 0 ? 'minus' : (row.difference ?? 0) > 0 ? 'plus' : ''">{{ row.difference === null ? '–' : signed(row.difference) }}</td>
              <td class="solution">
                <ResolutionEditor
                  v-if="row.difference"
                  :position="row"
                  :locations="store.locations"
                  :member-options="memberOptions"
                  :can-loan="canLoan"
                  :disabled="!isOpen || store.saving"
                  @save="payload => save(row, payload)"
                  @recount="recount(row)"
                />
                <span v-else-if="row.counted === null" class="muted">noch nicht gezählt</span>
                <span v-else class="muted">stimmt</span>
              </td>
            </tr>
            <tr v-if="!rows.length && !store.loading"><td colspan="5" class="muted">Keine Positionen in dieser Ansicht.</td></tr>
          </tbody>
        </table>
      </div>

      <section class="book">
        <div class="book__text">
          <strong>Inventur buchen</strong>
          <span>
            Erzeugt für jede geklärte Abweichung die passende Buchung (Aussortierung, Ausgabe, Umlagerung) und für den Rest
            eine Inventurkorrektur mit Verweis auf diese Inventur. Danach entspricht der Bestand dem Gezählten; die Inventur
            ist abgeschlossen und nur noch lesbar.
          </span>
          <ul v-if="summary.blockers?.length" class="blockers">
            <li v-for="problem in summary.blockers" :key="problem">{{ problem }}</li>
          </ul>
        </div>
        <Button
          v-if="isOpen"
          :label="`${summary.all_deviations ?? 0} Korrekturen buchen`"
          icon="pi pi-check"
          :disabled="Boolean(summary.blockers?.length) || store.saving"
          :loading="store.saving"
          @click="confirmBook"
        />
        <span v-else class="done">{{ count.status === 'booked' ? `Gebucht am ${formatDate(count.closed_at)}` : 'Abgebrochen' }}</span>
      </section>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import Button from 'primevue/button'
import Message from 'primevue/message'
import { useConfirm } from 'primevue/useconfirm'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import ResolutionEditor from '@/components/stocktaking/organisms/ResolutionEditor.vue'
import { useRoleMemberOptions } from '@/composables/useRoleMemberOptions'
import { useStocktakingStore } from '@/stores/stocktaking'
import { useAuthStore } from '@/stores/auth'
import type { ResolvePayload, StockCountPosition } from '@/types/stocktaking'

type Filter = 'open' | 'resolved' | 'deviation' | 'all'

const route = useRoute()
const store = useStocktakingStore()
const auth = useAuthStore()
const confirm = useConfirm()
const { memberOptions } = useRoleMemberOptions('inventory')
const countId = computed(() => Number(route.params.id))
const count = computed(() => (store.current?.id === countId.value ? store.current : null))
const isOpen = computed(() => count.value?.status === 'open')
const summary = computed(() => count.value?.summary ?? { positions: 0, counted: 0, deviations: 0, recount: 0, locations: 0 })
const canLoan = computed(() => auth.hasPerm('inventory.can_rent'))
const filter = ref<Filter>('open')
const filters: { value: Filter; label: string }[] = [
  { value: 'open', label: 'Offen' },
  { value: 'resolved', label: 'Geklärt' },
  { value: 'deviation', label: 'Alle Abweichungen' },
  { value: 'all', label: 'Alle Positionen' },
]
const rows = computed(() => store.positions)

function signed(value: number) {
  return value > 0 ? `+${value}` : `${value}`.replace('-', '−')
}

function formatDate(value: string | null) {
  return value ? new Date(value).toLocaleDateString('de-DE') : ''
}

async function loadRows() {
  await store.loadPositions({ reveal: '1', ...(filter.value === 'all' ? {} : { state: filter.value }) })
}

async function refresh() {
  await store.loadCount(countId.value, { quiet: true })
  await loadRows()
}

async function save(row: StockCountPosition, payload: ResolvePayload) {
  if (await store.resolve(row, payload)) await refresh()
}

async function recount(row: StockCountPosition) {
  if (await store.setReviewStatus(row, 'recount')) await refresh()
}

function confirmBook() {
  confirm.require({
    header: 'Inventur buchen?',
    message: 'Die Bestände werden auf die gezählten Mengen gesetzt. Das lässt sich nur noch über Gegenbuchungen korrigieren.',
    icon: 'pi pi-exclamation-triangle',
    acceptLabel: 'Buchen',
    rejectLabel: 'Abbrechen',
    accept: async () => {
      if (await store.book()) await loadRows()
    },
  })
}

function confirmCancel() {
  confirm.require({
    header: 'Inventur abbrechen?',
    message: 'Die Zählung wird verworfen, am Bestand ändert sich nichts.',
    icon: 'pi pi-exclamation-triangle',
    acceptLabel: 'Inventur abbrechen',
    rejectLabel: 'Weiter zählen',
    acceptClass: 'p-button-danger',
    accept: () => void store.cancel(),
  })
}

watch(filter, () => void loadRows())
onMounted(async () => {
  await store.loadCount(countId.value)
  if (!count.value?.can_book) return
  await Promise.all([loadRows(), store.loadLocations(count.value.department)])
})
</script>

<style scoped>
.review { display: flex; flex-direction: column; gap: var(--jf-space-2); max-width: 80rem; }
.tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(10rem, 1fr)); gap: var(--jf-space-1-5); }
.tile { background: var(--jf-color-card); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); padding: var(--jf-space-2); display: flex; flex-direction: column; gap: 2px; }
.tile span { font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
.tile strong { font-size: var(--jf-text-2xl); }
.warn { color: var(--jf-color-warning); }
.minus { color: var(--jf-color-danger); }
.plus { color: var(--p-blue-700); }
.toolbar { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1-5); }
.toolbar h2 { margin: 0; flex: 1 1 14rem; font-size: var(--jf-text-lg); }
.filters { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.filters button {
  font: inherit;
  font-size: var(--jf-text-sm);
  font-weight: var(--jf-weight-semibold);
  min-height: 2.25rem;
  padding: 0 var(--jf-space-1-5);
  border-radius: 999px;
  border: 1px solid var(--jf-color-border);
  background: var(--jf-color-card);
  color: var(--jf-color-text);
  cursor: pointer;
}
.filters button[aria-pressed='true'] { background: var(--jf-color-text); color: var(--jf-color-card); border-color: var(--jf-color-text); }
.table-wrap { overflow-x: auto; background: var(--jf-color-card); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); }
table { width: 100%; border-collapse: collapse; min-width: 52rem; font-size: var(--jf-text-sm); }
th { text-align: left; font-size: var(--jf-text-xs); text-transform: uppercase; letter-spacing: 0.04em; color: var(--jf-color-text-muted); padding: var(--jf-space-1-5) var(--jf-space-2); border-bottom: 1px solid var(--jf-color-border); }
td { padding: var(--jf-space-1-5) var(--jf-space-2); border-bottom: 1px solid var(--jf-color-border); vertical-align: top; }
td small { display: block; color: var(--jf-color-text-muted); }
.num { text-align: right; font-variant-numeric: tabular-nums; width: 6rem; }
td.num.minus, td.num.plus { font-weight: 800; }
.solution { min-width: 24rem; }
.muted { color: var(--jf-color-text-muted); }
.book { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-2); background: var(--jf-color-card); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); padding: var(--jf-space-2); }
.book__text { flex: 1 1 26rem; display: flex; flex-direction: column; gap: var(--jf-space-0-5); }
.book__text span { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.blockers { margin: var(--jf-space-0-5) 0 0; padding-left: 1.2rem; color: var(--jf-color-warning); font-size: var(--jf-text-sm); }
.done { color: var(--jf-color-success); font-weight: var(--jf-weight-semibold); }
</style>
