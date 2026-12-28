<template>
  <div class="stats-page">
    <OperationsAreaHeader active="statistics" />
    <div class="filters">
      <label>Jahr<Select v-model="year" :options="years" /></label>
      <label v-if="departments.length > 1">Abteilung<Select v-model="department" :options="departments" option-label="name" option-value="id" show-clear placeholder="Alle" /></label>
    </div>
    <StateView v-if="store.loading && !stats" kind="loading" />
    <StateView v-else-if="store.loadError" :kind="stateForError(store.loadError)" @retry="load" />
    <StateView v-else-if="stats && !stats.operations" kind="empty" :title="`Keine Einsätze in ${stats.year}`" message="Wähle ein anderes Jahr." />
    <template v-else-if="stats">
      <dl class="card totals">
        <div><dt>Einsätze</dt><dd>{{ stats.operations }}</dd></div>
        <div><dt>Einsatzstunden aller Kräfte</dt><dd>{{ hours(stats.person_hours) }}</dd></div>
        <div><dt>Einsätze unter Atemschutz (je Person)</dt><dd>{{ stats.respiratory_uses }}</dd></div>
        <div><dt>Gerettete Personen</dt><dd>{{ stats.people_rescued }}</dd></div>
      </dl>
      <div class="columns">
        <section class="card" aria-labelledby="stats-kinds">
          <h2 id="stats-kinds">Nach Einsatzart</h2>
          <table>
            <thead><tr><th>Einsatzart</th><th class="number">Einsätze</th><th class="number">Stunden</th></tr></thead>
            <tbody><tr v-for="row in stats.kinds" :key="row.kind"><td>{{ row.kind }}</td><td class="number">{{ row.count }}</td><td class="number">{{ hours(row.person_hours) }}</td></tr></tbody>
          </table>
        </section>
        <section class="card" aria-labelledby="stats-months">
          <h2 id="stats-months">Nach Monat</h2>
          <table>
            <thead><tr><th>Monat</th><th class="number">Einsätze</th></tr></thead>
            <tbody><tr v-for="row in stats.months" :key="row.month"><td>{{ monthName(row.month) }}</td><td class="number">{{ row.count }}</td></tr></tbody>
          </table>
        </section>
      </div>
      <p class="muted">Stunden zählen ab Ausrücken bis Einrücken des Fahrzeugs, sonst ab Alarm bis Einsatzende. Einsätze ohne Ende zählen keine Stunden.</p>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import Select from 'primevue/select'
import StateView, { stateForError } from '@/components/common/StateView.vue'
import OperationsAreaHeader from '@/components/operations/organisms/OperationsAreaHeader.vue'
import { useDepartmentsStore } from '@/stores/departments'
import { useOperationsStore } from '@/stores/operations'

const store = useOperationsStore()
const thisYear = new Date().getFullYear()
const years = Array.from({ length: 10 }, (_, index) => thisYear - index)
const year = ref(thisYear)
const department = ref<number | null>(null)
const departments = computed(() => useDepartmentsStore().departments)
const stats = computed(() => store.statistics)

const hours = (value: number) => value.toLocaleString('de-DE', { maximumFractionDigits: 1 })
const monthName = (month: number) => new Date(2000, month - 1, 1).toLocaleDateString('de-DE', { month: 'long' })
const load = () => store.fetchStatistics(year.value, department.value)
watch([year, department], load)
onMounted(load)
</script>

<style scoped src="../../components/operations/organisms/operationCards.css"></style>
<style scoped>
.stats-page { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-2); }
.filters { display: flex; flex-wrap: wrap; gap: var(--jf-space-1-5); }
.filters label { display: grid; gap: 4px; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.totals { grid-template-columns: repeat(auto-fit, minmax(min(11rem, 100%), 1fr)); margin: 0; }
.totals dt { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.totals dd { margin: 0; font-size: var(--jf-text-2xl); font-weight: var(--jf-weight-bold); }
.columns { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(18rem, 100%), 1fr)); gap: var(--jf-space-2); align-items: start; }
table { width: 100%; border-collapse: collapse; font-size: var(--jf-text-sm); }
th, td { padding: var(--jf-space-1) 0; border-top: 1px solid var(--jf-color-border); text-align: left; }
thead th { border-top: 0; color: var(--jf-color-text-muted); }
.number { text-align: right; font-variant-numeric: tabular-nums; }
</style>
