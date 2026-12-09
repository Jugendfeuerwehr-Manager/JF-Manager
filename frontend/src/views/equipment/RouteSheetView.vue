<template>
  <div class="sheet">
    <header class="sheet__head">
      <div>
        <h1>Laufzettel Prüfungen</h1>
        <p class="muted">{{ rows.length }} Prüfungen · sortiert nach Laufweg (Fahrzeug → Geräteraum → Standort → Person) · Stand {{ today }}</p>
      </div>
      <Button class="no-print" label="Drucken" icon="pi pi-print" @click="print" />
    </header>
    <StateView v-if="state" :kind="state" />
    <section v-for="section in sections" :key="section.key" class="sheet__section">
      <h2>{{ section.label }} <span class="muted">({{ section.rows.length }})</span></h2>
      <table>
        <thead>
          <tr><th class="check" scope="col"><span class="sr-only">Erledigt</span></th><th scope="col">Stück</th><th scope="col">Prüfung</th><th scope="col">Fällig</th><th scope="col">Person</th><th scope="col">Bemerkung</th></tr>
        </thead>
        <tbody>
          <tr v-for="row in section.rows" :key="row.id">
            <td class="check"><span class="box" aria-hidden="true"></span></td>
            <td><strong>{{ row.asset.name }}</strong> <span class="mono">{{ row.asset.number }}</span><span v-if="row.asset.size"> · {{ row.asset.size }}</span><br /><span class="muted">{{ row.asset.group.name }}<template v-if="row.asset.barcode"> · {{ row.asset.barcode }}</template></span></td>
            <td>{{ row.title }}</td>
            <td :class="{ overdue: row.bucket === 'overdue' }">{{ formatDay(row.due_date) }}</td>
            <td>{{ row.asset.member?.name ?? '' }}</td>
            <td class="notes"></td>
          </tr>
        </tbody>
      </table>
    </section>
    <footer class="sheet__foot">Geprüft von: ______________________ &nbsp; Datum: ____________ &nbsp; Unterschrift: ______________________</footer>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import Button from 'primevue/button'
import StateView, { stateForError, type StateKind } from '@/components/common/StateView.vue'
import { equipmentApi } from '@/api/equipment'
import { classifyApiError } from '@/utils/apiError'
import type { DueRow } from '@/types/equipment'
import { formatDay } from '@/utils/equipmentDue'

const route = useRoute()
const rows = ref<DueRow[]>([])
const state = ref<StateKind | null>('loading')
const today = new Date().toLocaleDateString('de-DE')

const sections = computed(() => {
  const order: { key: string; label: string; rows: DueRow[] }[] = []
  for (const row of rows.value) {
    let section = order.find((s) => s.key === row.section.key)
    if (!section) order.push((section = { key: row.section.key, label: row.section.label, rows: [] }))
    section.rows.push(row)
  }
  return order
})

function print() {
  window.print()
}

onMounted(async () => {
  try {
    const ids = typeof route.query.ids === 'string' ? route.query.ids : ''
    const response = await equipmentApi.due({ ids, group_by: 'location' }, 1000)
    rows.value = response.data.results
    state.value = rows.value.length ? null : 'empty'
  } catch (error) {
    state.value = stateForError(classifyApiError(error))
  }
})
</script>

<style scoped>
.sheet { display: grid; gap: var(--jf-space-2); }
.sheet__head { display: flex; justify-content: space-between; align-items: flex-start; gap: var(--jf-space-2); }
h1 { margin: 0; font-size: var(--jf-text-xl); }
h2 { margin: 0 0 var(--jf-space-1); font-size: var(--jf-text-md); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); font-weight: normal; }
.mono { font-family: ui-monospace, Consolas, monospace; }
table { width: 100%; border-collapse: collapse; font-size: var(--jf-text-sm); }
th, td { text-align: left; vertical-align: top; padding: 6px 8px; border-bottom: 1px solid var(--jf-color-border); }
th { font-size: var(--jf-text-xs); text-transform: uppercase; letter-spacing: 0.05em; color: var(--jf-color-text-muted); }
.check { width: 28px; }
.box { display: inline-block; width: 16px; height: 16px; border: 1.5px solid currentColor; border-radius: 3px; }
.notes { width: 22%; }
.overdue { color: var(--jf-color-danger); font-weight: var(--jf-weight-bold); }
.sheet__foot { margin-top: var(--jf-space-3); font-size: var(--jf-text-sm); }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
.sheet__section { break-inside: auto; }
tr { break-inside: avoid; }
@media print {
  .no-print { display: none !important; }
}
</style>
