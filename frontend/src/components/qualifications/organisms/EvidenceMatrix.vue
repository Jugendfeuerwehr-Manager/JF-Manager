<template>
  <StateView v-if="store.loading && !store.matrix" kind="loading" />
  <StateView v-else-if="store.loadError" :kind="stateForError(store.loadError)" @retry="store.fetchMatrix()" />
  <StateView v-else-if="store.matrix && !store.matrix.types.length" kind="empty" title="Noch keine Nachweise" message="Erfasse einen Lehrgang für mehrere Personen, dann erscheinen sie hier." />
  <div v-else-if="store.matrix" class="page">
    <InputText v-model="search" type="search" placeholder="Person suchen" aria-label="Person suchen" class="search" />
    <ul v-if="isMobile" class="cards">
      <li v-for="person in people" :key="person.id">
        <details>
          <summary><strong>{{ person.name }}</strong><StatusBadge :label="summaryOf(person.id).label" :severity="summaryOf(person.id).severity" /></summary>
          <dl>
            <div v-for="type in held(person.id)" :key="type.id"><dt>{{ type.name }}</dt><dd :class="`state-${cellOf(person.id, type.id).state}`">{{ cellSentence(cellOf(person.id, type.id)) }}</dd></div>
          </dl>
        </details>
      </li>
    </ul>
    <div v-else class="scroll" tabindex="0" role="region" aria-label="Personen und Nachweise">
      <table>
        <thead><tr><th scope="col">Person</th><th v-for="type in store.matrix.types" :key="type.id" scope="col">{{ type.name }}</th></tr></thead>
        <tbody>
          <tr v-for="person in people" :key="person.id">
            <th scope="row">{{ person.name }}</th>
            <td v-for="type in store.matrix.types" :key="type.id">
              <button type="button" class="cell" :class="`state-${cellOf(person.id, type.id).state}`" :aria-pressed="picked?.person === person.id && picked.type === type.id" :aria-label="`${person.name}, ${type.name}: ${cellSentence(cellOf(person.id, type.id))}`" @click="picked = { person: person.id, type: type.id }">{{ cellText(cellOf(person.id, type.id)) }}</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <section v-if="detail && !isMobile" class="detail" aria-live="polite">
      <div><h2>{{ detail.person }}, {{ detail.type.name }}</h2><p class="muted">{{ detail.text }}</p></div>
      <Button v-if="mayAdd" label="Nachweis erfassen" icon="pi pi-plus" severity="secondary" outlined @click="router.push({ name: 'qualification-bulk', query: { art: detail.type.id, person: picked!.person } })" />
    </section>
    <p class="muted">Datum: gültig bis. „über GF“ heißt: durch die höhere Qualifikation erfüllt. Gelb läuft in 90 Tagen ab.<template v-if="!store.matrix.medical"> Medizinische Nachweise siehst du nicht.</template></p>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import StateView, { stateForError } from '@/components/common/StateView.vue'
import StatusBadge, { type StatusSeverity } from '@/components/common/StatusBadge.vue'
import { useMobile } from '@/composables/useMobile'
import { useAuthStore } from '@/stores/auth'
import { useDepartmentsStore } from '@/stores/departments'
import { useReadinessStore } from '@/stores/readiness'
import type { EvidenceCell } from '@/types/readiness'
import { cellSentence, cellText } from '@/utils/evidence'

const store = useReadinessStore()
const departments = useDepartmentsStore()
const auth = useAuthStore()
const router = useRouter()
const { isMobile } = useMobile()
const search = ref('')
const picked = ref<{ person: number; type: number } | null>(null)
const MISSING: EvidenceCell = { state: 'missing', until: null, via: '' }

const mayAdd = computed(() => auth.hasPerm('qualifications.add_qualification'))
const byId = computed(() => new Map((store.matrix?.people ?? []).map((person) => [person.id, person])))
const people = computed(() => (store.matrix?.people ?? []).filter((person) => person.name.toLowerCase().includes(search.value.trim().toLowerCase())))
const cellOf = (person: number, type: number) => byId.value.get(person)?.cells[type] ?? MISSING
const held = (person: number) => (store.matrix?.types ?? []).filter((type) => cellOf(person, type.id).state !== 'missing')
const detail = computed(() => {
  const type = store.matrix?.types.find((entry) => entry.id === picked.value?.type)
  const person = picked.value && byId.value.get(picked.value.person)
  if (!type || !person) return null
  const text = cellSentence(cellOf(person.id, type.id))
  return { person: person.name, type, text: `${text.charAt(0).toUpperCase()}${text.slice(1)}.` }
})
function summaryOf(person: number): { label: string; severity: StatusSeverity } {
  const states = (store.matrix?.types ?? []).map((type) => cellOf(person, type.id).state)
  const count = (state: string) => states.filter((entry) => entry === state).length
  if (count('expired')) return { label: `${count('expired')} abgelaufen`, severity: 'danger' }
  if (count('soon')) return { label: `${count('soon')} ${count('soon') === 1 ? 'läuft' : 'laufen'} ab`, severity: 'warning' }
  return count('valid') ? { label: 'Alles gültig', severity: 'success' } : { label: 'Keine Nachweise', severity: 'neutral' }
}
onMounted(store.fetchMatrix)
watch(() => departments.activeDepartmentId, () => { picked.value = null; void store.fetchMatrix() })
</script>

<style scoped>
.page { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-2); }
.search { width: min(22rem, 100%); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.scroll { overflow: auto; max-height: 70vh; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
.scroll:focus-visible, .cell:focus-visible, summary:focus-visible { outline: var(--jf-focus-ring); outline-offset: 1px; }
table { border-collapse: separate; border-spacing: 0; min-width: 100%; font-size: var(--jf-text-sm); }
th, td { padding: 3px; border-top: 1px solid var(--jf-color-border); text-align: left; }
thead th { position: sticky; top: 0; z-index: 1; padding: var(--jf-space-1); min-width: 7rem; border-top: 0; background: var(--jf-color-ground); vertical-align: bottom; }
th:first-child { position: sticky; left: 0; z-index: 1; padding-left: var(--jf-space-2); min-width: 10rem; background: var(--jf-color-card); }
thead th:first-child { z-index: 2; background: var(--jf-color-ground); }
.cell { width: 100%; min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1); border: 1px solid transparent; border-radius: var(--jf-radius-md); background: none; color: var(--jf-color-text-muted); font: inherit; text-align: left; white-space: nowrap; cursor: pointer; }
.cell[aria-pressed='true'] { border: 2px solid var(--jf-color-text); }
.state-valid { color: var(--jf-color-success); }
.state-soon { color: var(--jf-color-warning); }
.state-expired { color: var(--jf-color-danger); }
.cell.state-valid { background: var(--jf-color-success-surface); }
.cell.state-soon { background: var(--jf-color-warning-surface); border-color: var(--jf-color-warning); }
.cell.state-expired { background: var(--jf-color-danger-surface); border-color: var(--jf-color-danger); }
.detail { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--jf-space-1-5); padding: 1.25rem; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
h2 { margin: 0; font-size: var(--jf-text-lg); }
.cards { list-style: none; margin: 0; padding: 0; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
.cards li + li { border-top: 1px solid var(--jf-color-border); }
summary { display: flex; align-items: center; justify-content: space-between; gap: var(--jf-space-1); min-height: 3.25rem; padding: 0 var(--jf-space-2); cursor: pointer; }
dl { margin: 0; padding: 0 var(--jf-space-2) var(--jf-space-1-5); }
dl div { display: flex; justify-content: space-between; gap: var(--jf-space-1-5); padding: var(--jf-space-1) 0; border-top: 1px solid var(--jf-color-border); font-size: var(--jf-text-sm); }
dd { margin: 0; text-align: right; }
</style>
