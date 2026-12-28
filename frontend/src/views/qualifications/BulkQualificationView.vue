<template>
  <AppPage>
    <OverviewHeader eyebrow="Qualifikationen" title="Lehrgang oder Übung für mehrere erfassen" subtitle="Einmal ausfüllen. Jede Person bekommt ihren eigenen Nachweis.">
      <template #actions><Button label="Zur Übersicht" icon="pi pi-angle-left" severity="secondary" outlined @click="router.push({ name: 'qualifications' })" /></template>
    </OverviewHeader>
    <form class="layout" @submit.prevent="save">
      <section class="card" aria-labelledby="what-title">
        <h2 id="what-title">Was wurde erworben?</h2>
        <label class="field" for="bulk-type">Qualifikation<Select v-model="type" input-id="bulk-type" :options="qualifications.qualificationTypes" option-label="name" option-value="id" filter placeholder="Auswählen" /></label>
        <div class="pair">
          <label class="field">Datum<InputText v-model="acquired" type="date" required :max="today" /></label>
          <label v-if="kind?.expires" class="field">Gültig bis<InputText v-model="expires" type="date" :min="acquired" /></label>
        </div>
        <label class="field">Ausgestellt von<InputText v-model="issuedBy" maxlength="200" placeholder="z. B. Übungsstrecke des Kreises" /></label>
        <label class="field">Notiz<InputText v-model="note" maxlength="500" /></label>
        <p class="muted">Eine Teilnehmerliste enthält alle Namen. Hänge sie deshalb nicht an einzelne Personen, sondern bewahre sie beim Dienst auf.</p>
      </section>

      <section class="card" aria-labelledby="who-title">
        <h2 id="who-title">Wer war dabei?</h2>
        <StateView v-if="store.loading && !store.candidates" kind="loading" />
        <StateView v-else-if="store.loadError" :kind="stateForError(store.loadError)" @retry="load" />
        <template v-else-if="store.candidates">
          <label v-if="store.candidates.services.length" class="field" for="bulk-service">Anwesende übernehmen
            <Select v-model="service" input-id="bulk-service" :options="services" option-label="label" option-value="id" show-clear placeholder="Dienst wählen" @change="takeOver" />
          </label>
          <InputText v-model="search" type="search" placeholder="Person suchen" aria-label="Person suchen" />
          <ul class="people">
            <li v-for="person in shown" :key="person.id">
              <button type="button" class="person" :aria-pressed="person.id in chosen" :disabled="person.own" @click="toggle(person.id)">
                <i :class="person.id in chosen ? 'pi pi-check-circle' : 'pi pi-circle'" aria-hidden="true"></i>
                <span class="person__text"><strong>{{ person.name }}</strong><span :class="store.problems[person.id] ? 'late' : `state-${person.current?.state ?? 'none'}`">{{ store.problems[person.id] ?? hint(person) }}</span></span>
              </button>
              <button v-if="person.id in chosen" type="button" class="result" :class="{ 'result--failed': !chosen[person.id] }" :aria-label="`${person.name}: ${chosen[person.id] ? 'bestanden' : 'nicht bestanden'}, ändern`" @click="chosen[person.id] = !chosen[person.id]">{{ chosen[person.id] ? 'Bestanden' : 'Nicht bestanden' }}</button>
            </li>
          </ul>
          <p v-if="!shown.length" class="muted">Niemand gefunden.</p>
        </template>
        <div class="foot">
          <p class="muted" aria-live="polite">{{ passed }} bestanden, {{ count - passed }} nicht bestanden</p>
          <p v-if="store.error" class="late" role="alert">{{ store.error }}</p>
          <Button type="submit" icon="pi pi-check" :label="count === 1 ? '1 Nachweis speichern' : `${count} Nachweise speichern`" :disabled="!type || !acquired || !count" :loading="store.busy" />
        </div>
      </section>
    </form>
  </AppPage>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Select from 'primevue/select'
import { useToast } from 'primevue/usetoast'
import StateView, { stateForError } from '@/components/common/StateView.vue'
import AppPage from '@/components/layout/AppPage.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import { useDepartmentsStore } from '@/stores/departments'
import { useQualificationsStore } from '@/stores/qualifications'
import { useReadinessStore } from '@/stores/readiness'
import type { BulkPerson } from '@/types/readiness'
import { toIsoDate } from '@/utils/calendarLayout'
import { formatDay } from '@/utils/equipmentDue'
import { addMonths, cellSentence } from '@/utils/evidence'

const route = useRoute()
const router = useRouter()
const toast = useToast()
const store = useReadinessStore()
const qualifications = useQualificationsStore()
const departments = useDepartmentsStore()

const today = toIsoDate(new Date())
const type = ref<number | null>(Number(route.query.art) || null)
const acquired = ref(today)
const expires = ref('')
const issuedBy = ref('')
const note = ref('')
const search = ref('')
const service = ref<number | null>(null)
/** Member id to "passed". */
const chosen = ref<Record<number, boolean>>(Number(route.query.person) ? { [Number(route.query.person)]: true } : {})

const kind = computed(() => qualifications.qualificationTypes.find((entry) => entry.id === type.value))
const count = computed(() => Object.keys(chosen.value).length)
const passed = computed(() => Object.values(chosen.value).filter(Boolean).length)
const services = computed(() => (store.candidates?.services ?? []).map((entry) => ({ id: entry.id, label: `${formatDay(entry.date)} ${entry.title}, ${entry.present.length} anwesend` })))
const shown = computed(() => (store.candidates?.people ?? []).filter((person) => person.name.toLowerCase().includes(search.value.trim().toLowerCase())))

function hint(person: BulkPerson) {
  if (person.own) return 'Eigene Nachweise erfasst eine andere Person'
  return person.current ? cellSentence(person.current) : ''
}
function toggle(id: number) {
  if (id in chosen.value) delete chosen.value[id]
  else chosen.value[id] = true
}
function takeOver() {
  const entry = store.candidates?.services.find((row) => row.id === service.value)
  if (!entry) return
  const allowed = new Set(store.candidates!.people.filter((person) => !person.own).map((person) => person.id))
  chosen.value = Object.fromEntries(entry.present.filter((id) => allowed.has(id)).map((id) => [id, chosen.value[id] ?? true]))
  acquired.value = entry.date
  if (entry.awards_type) type.value = entry.awards_type
  if (entry.place && !issuedBy.value) issuedBy.value = entry.place
  if (!note.value) note.value = `Aus dem Dienst „${entry.title}“ vom ${formatDay(entry.date)}`
}
const load = () => store.fetchCandidates(type.value ?? undefined)

async function save() {
  const saved = await store.record({
    type: type.value!, date_acquired: acquired.value, date_expires: expires.value || null, issued_by: issuedBy.value.trim(), note: note.value.trim(),
    people: Object.entries(chosen.value).map(([member, result]) => ({ member: Number(member), passed: result })),
  })
  if (!saved) return
  toast.add({ severity: 'success', summary: `${count.value} ${count.value === 1 ? 'Nachweis' : 'Nachweise'} gespeichert`, life: 3000 })
  void router.push({ name: 'qualifications', query: { tab: 'people' } })
}

watch([kind, acquired], () => {
  const months = kind.value?.expires ? kind.value.validity_period : null
  expires.value = months && acquired.value ? addMonths(acquired.value, months) : ''
})
watch(type, load)
watch(() => departments.activeDepartmentId, () => { chosen.value = {}; void load() })
onMounted(async () => {
  store.error = null
  store.problems = {}
  await Promise.all([qualifications.fetchQualificationTypes(), load()])
  const wanted = Number(route.query.dienst)
  if (wanted && store.candidates?.services.some((entry) => entry.id === wanted)) {
    service.value = wanted
    takeOver()
  }
})
</script>

<style scoped>
.layout { display: grid; grid-template-columns: minmax(0, 2fr) minmax(0, 3fr); gap: var(--jf-space-2); align-items: start; }
.card { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-2); padding: 1.25rem; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
h2 { margin: 0; font-size: var(--jf-text-lg); }
.field { display: grid; gap: var(--jf-space-0-5); min-width: 0; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.pair { display: grid; grid-template-columns: repeat(auto-fit, minmax(9rem, 1fr)); gap: var(--jf-space-1-5); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.people { list-style: none; margin: 0; padding: 0; }
.people li { display: flex; align-items: center; gap: var(--jf-space-1); padding: var(--jf-space-0-5) 0; border-top: 1px solid var(--jf-color-border); }
.person { flex: 1; min-width: 0; display: flex; align-items: center; gap: var(--jf-space-1-5); min-height: 3rem; padding: 0 var(--jf-space-1); border: 0; border-radius: var(--jf-radius-md); background: none; color: var(--jf-color-text); font: inherit; text-align: left; cursor: pointer; }
.person:disabled { cursor: not-allowed; opacity: 0.7; }
.person[aria-pressed='true'] { background: var(--jf-color-selected); }
.person[aria-pressed='true'] i { color: var(--jf-color-primary); }
.person__text { display: grid; min-width: 0; font-size: var(--jf-text-sm); }
.person__text span { color: var(--jf-color-text-muted); }
.person__text .state-expired, .person__text .late, .late { color: var(--jf-color-danger); }
.person__text .state-soon { color: var(--jf-color-warning); }
.result { flex: none; min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1-5); border: 1px solid var(--jf-color-success); border-radius: var(--jf-radius-md); background: var(--jf-color-card); color: var(--jf-color-success); font: inherit; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); cursor: pointer; }
.result--failed { border-color: var(--jf-color-danger); color: var(--jf-color-danger); }
.person:focus-visible, .result:focus-visible { outline: var(--jf-focus-ring); outline-offset: 1px; }
.late { margin: 0; font-size: var(--jf-text-sm); }
.foot { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--jf-space-1-5); }
@media (max-width: 899px) {
  .layout { grid-template-columns: minmax(0, 1fr); }
  .foot { position: sticky; bottom: 0; padding: var(--jf-space-1-5) 0; background: var(--jf-color-card); }
  .foot :deep(.p-button) { flex: 1 1 100%; }
}
@media (max-width: 479px) { .result { max-width: 6.5rem; } }
</style>
