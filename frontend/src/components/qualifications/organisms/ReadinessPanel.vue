<template>
  <StateView v-if="store.loading && !store.overview" kind="loading" />
  <StateView v-else-if="store.loadError" :kind="stateForError(store.loadError)" @retry="store.fetchOverview()" />
  <div v-else-if="store.overview" class="page">
    <section class="card" aria-labelledby="demand-title">
      <div class="between">
        <div>
          <h2 id="demand-title">Reichen unsere Leute für den Einsatz?</h2>
          <p class="muted">Gezählt wird nur, wer alle nötigen Nachweise gültig hat.</p>
        </div>
        <Button v-if="store.overview.can_manage" label="Funktion hinzufügen" icon="pi pi-plus" severity="secondary" outlined @click="edit(null)" />
      </div>
      <p v-if="!store.overview.functions.length" class="hint">
        {{ store.overview.can_manage ? 'Lege fest, wie viele Personen ihr je Funktion braucht und welche Nachweise dafür nötig sind.' : 'Der Bedarf ist noch nicht festgelegt. Das macht die Einsatzleitung oder Zugführung.' }}
      </p>
      <div v-else class="tiles" role="group" aria-label="Funktion wählen">
        <button v-for="row in store.overview.functions" :key="row.id" type="button" class="tile" :aria-pressed="row.id === current?.id" @click="chosen = row.id">
          <span class="tile__name">{{ row.name }}</span>
          <span><strong class="tile__number">{{ row.available }}</strong> von {{ row.needed }} nötig</span>
          <span :class="`is-${demandLabel(row).severity}`">{{ demandLabel(row).label }}</span>
          <span class="muted">{{ row.expiring ? `${row.expiring} ${row.expiring === 1 ? 'läuft' : 'laufen'} in 90 Tagen ab` : 'Nichts läuft in 90 Tagen ab' }}</span>
        </button>
      </div>
    </section>

    <section v-if="current" class="card" aria-labelledby="function-title">
      <div class="between">
        <div>
          <h2 id="function-title">{{ current.name }}</h2>
          <p class="muted">Nötig: {{ current.types.map((type) => type.name).join(', ') || 'nur Nachweise, die du nicht sehen darfst' }}</p>
        </div>
        <Button v-if="store.overview.can_manage" label="Bedarf ändern" icon="pi pi-pencil" severity="secondary" outlined @click="edit(current)" />
      </div>
      <p v-if="current.provisional" class="hint">Ob die ärztliche Eignung vorliegt, sehen nur Berechtigte. Die Zahl hier ist deshalb vorläufig.</p>
      <ul v-if="current.people.length" class="people">
        <li v-for="person in current.people" :key="person.id">
          <strong>{{ person.name }}</strong>
          <StatusBadge :label="personLabel(person.state, current.provisional).label" :severity="personLabel(person.state, current.provisional).severity" />
          <span class="muted">{{ personReason(person, current) }}</span>
        </li>
      </ul>
      <p v-else class="muted">Noch niemand hat einen der nötigen Nachweise.</p>
    </section>
    <FunctionDemandDialog v-if="dialog" v-model:visible="dialog" :row="editing" />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import Button from 'primevue/button'
import StateView, { stateForError } from '@/components/common/StateView.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import FunctionDemandDialog from '@/components/qualifications/organisms/FunctionDemandDialog.vue'
import { useDepartmentsStore } from '@/stores/departments'
import { useReadinessStore } from '@/stores/readiness'
import type { FunctionRow } from '@/types/readiness'
import { demandLabel, personLabel, personReason } from '@/utils/evidence'

const store = useReadinessStore()
const departments = useDepartmentsStore()
const chosen = ref<number | null>(null)
const dialog = ref(false)
const editing = ref<FunctionRow | null>(null)

/** Opens on the function that needs attention first. */
const current = computed(() => {
  const rows = store.overview?.functions ?? []
  return rows.find((row) => row.id === chosen.value) ?? rows.find((row) => row.available < row.needed) ?? rows[0] ?? null
})
function edit(row: FunctionRow | null) {
  editing.value = row
  dialog.value = true
}
onMounted(store.fetchOverview)
watch(() => departments.activeDepartmentId, store.fetchOverview)
</script>

<style scoped>
.page { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-2); }
.card { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-1-5); padding: 1.25rem; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
.between { display: flex; flex-wrap: wrap; align-items: flex-start; justify-content: space-between; gap: var(--jf-space-1-5); }
h2 { margin: 0; font-size: var(--jf-text-lg); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.hint { margin: 0; padding: var(--jf-space-1-5); border-radius: var(--jf-radius-md); background: var(--jf-color-ground); font-size: var(--jf-text-sm); }
.tiles { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(15rem, 100%), 1fr)); gap: var(--jf-space-1-5); }
.tile { display: grid; gap: 2px; padding: var(--jf-space-1-5) var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); text-align: left; cursor: pointer; }
.tile[aria-pressed='true'] { border-color: var(--jf-color-primary); box-shadow: inset 0 0 0 1px var(--jf-color-primary); background: var(--jf-color-selected); }
.tile:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.tile__name { font-size: var(--jf-text-md); font-weight: var(--jf-weight-semibold); }
.tile__number { font-size: var(--jf-text-2xl); }
.is-danger, .is-warning, .is-success { font-weight: var(--jf-weight-semibold); }
.is-danger { color: var(--jf-color-danger); }
.is-warning { color: var(--jf-color-warning); }
.is-success { color: var(--jf-color-success); }
.people { list-style: none; margin: 0; padding: 0; }
.people li { display: grid; grid-template-columns: minmax(10rem, 1fr) minmax(9rem, 1fr) minmax(0, 2fr); align-items: center; gap: var(--jf-space-1) var(--jf-space-2); min-height: 3rem; padding: var(--jf-space-1) 0; border-top: 1px solid var(--jf-color-border); }
.people li > :nth-child(2) { justify-self: start; }
@media (max-width: 767px) {
  .people li { grid-template-columns: minmax(0, 1fr) auto; }
  .people li > :last-child { grid-column: 1 / -1; }
  .tiles { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .tile { padding: var(--jf-space-1-5); }
}
</style>
