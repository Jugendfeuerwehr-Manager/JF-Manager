<template>
  <div class="vehicle-report">
    <StateView v-if="store.loading" kind="loading" />
    <StateView v-else-if="store.loadError" :kind="stateForError(store.loadError)" @retry="load"><Button label="Zum Einsatz" severity="secondary" @click="leave" /></StateView>
    <template v-else-if="report && draft">
      <header class="head">
        <button type="button" class="tile leave" aria-label="Zurück zum Einsatz" @click="leave"><i class="pi pi-arrow-left" aria-hidden="true"></i></button>
        <div class="head__text">
          <h1>{{ report.line.vehicle_ref.name }} · {{ report.operation.keyword || 'Einsatz' }}</h1>
          <p>{{ [report.operation.place, `Alarm ${formatClock(report.operation.alarm_at)}`, `Bericht von ${report.author_name || auth.user?.first_name || ''}`].filter(Boolean).join(' · ') }}</p>
        </div>
        <span class="state" role="status"><i :class="stateInfo.icon" aria-hidden="true"></i> {{ stateInfo.text }}</span>
        <button type="button" class="tile night" :aria-pressed="night" @click="night = !night"><i :class="night ? 'pi pi-sun' : 'pi pi-moon'" aria-hidden="true"></i><span>{{ night ? 'Tagansicht' : 'Nachtansicht' }}</span></button>
      </header>
      <div class="body">
        <nav ref="stepBar" class="steps" aria-label="Schritte">
          <button v-for="(item, index) in steps" :key="item" type="button" class="tile step" :class="{ 'is-on': index === step }" :aria-current="index === step ? 'step' : undefined" @click="step = index">{{ item }}</button>
        </nav>
        <main ref="content" class="content" tabindex="-1">
          <div v-if="store.state === 'conflict'" class="tile notice" role="alert">
            <p><strong>Der Bericht wurde inzwischen auf einem anderen Gerät geändert.</strong> Deine Eingaben sind auf diesem Tablet gesichert.</p>
            <div class="notice__actions">
              <Button label="Meine Eingaben übernehmen" @click="store.resolveConflict(true)" />
              <Button label="Stand vom anderen Gerät" severity="secondary" outlined @click="store.resolveConflict(false)" />
            </div>
          </div>
          <p v-if="store.error" class="tile notice notice--error" role="alert"><i class="pi pi-exclamation-triangle" aria-hidden="true"></i> {{ store.error }}</p>
          <label v-if="report.operation.locked" class="tile notice">Der Einsatz ist abgeschlossen. Änderungen brauchen eine Begründung.
            <input v-model="store.reason" type="text" maxlength="200" @change="store.save()" />
          </label>
          <VehicleCrewStep
            v-if="step === 0" :seats="report.seats" :crew="draft.crew" :candidates="store.candidates" :names="store.names" :other-departments="store.otherDepartments"
            :vehicle-name="report.line.vehicle_ref.name" :licence="store.licence" @change="setCrew" @show-all="showAll"
          />
          <VehicleTimesStep v-else-if="step === 1" :times="draft.times" :alarm-at="report.operation.alarm_at" @change="store.change({ times: $event })" />
          <VehicleRespiratoryStep
            v-else-if="step === 2" :entries="draft.respiratory" :candidates="store.candidates" :crew="draft.crew" :seats="report.seats" :names="store.names" :people="report.people" :load="report.load"
            :assets="report.respiratory_assets" @change="store.change({ respiratory: $event })"
          />
          <section v-else-if="step === 3" class="activity" aria-labelledby="step-activity">
            <h2 id="step-activity">Was hat euer Fahrzeug gemacht?</h2>
            <ReportQuestions :schema="report.schema" :answers="draft.answers" large @change="store.change({ answers: $event })" />
          </section>
          <VehicleEquipmentStep
            v-else-if="step === 4" :vehicle-name="report.line.vehicle_ref.name" :load="report.load" :extra="report.extra_equipment" :used="draft.equipment"
            :problems="draft.problems" :missing="report.missing" @used="store.change({ equipment: $event })" @problems="store.change({ problems: $event })"
          />
          <VehicleSubmitStep v-else :report="report" :draft="draft" :names="store.names" :open="open" @text="store.change({ text: $event })" />
        </main>
      </div>
      <footer class="foot">
        <button type="button" class="tile back" :disabled="step === 0" @click="step--">Zurück</button>
        <span class="foot__count">Schritt {{ step + 1 }} von {{ steps.length }}</span>
        <button v-if="step < steps.length - 1" type="button" class="next" @click="step++">Weiter: {{ steps[step + 1] }}</button>
        <button v-else-if="report.status === 'submitted' && store.state === 'saved'" type="button" class="next" @click="signOut">Fertig, abmelden</button>
        <button v-else type="button" class="next" :disabled="sending || open.length > 0" @click="submit">{{ sending ? 'Wird gesendet …' : 'Bericht absenden' }}</button>
      </footer>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'
import StateView, { stateForError } from '@/components/common/StateView.vue'
import ReportQuestions from '@/components/operations/molecules/ReportQuestions.vue'
import VehicleCrewStep from '@/components/operations/organisms/VehicleCrewStep.vue'
import VehicleEquipmentStep from '@/components/operations/organisms/VehicleEquipmentStep.vue'
import VehicleRespiratoryStep from '@/components/operations/organisms/VehicleRespiratoryStep.vue'
import VehicleSubmitStep from '@/components/operations/organisms/VehicleSubmitStep.vue'
import VehicleTimesStep from '@/components/operations/organisms/VehicleTimesStep.vue'
import { overrideDarkMode } from '@/composables/useTheme'
import { useAuthStore } from '@/stores/auth'
import { useVehicleReportStore, type VehicleReportState } from '@/stores/vehicleReport'
import type { CrewEntry } from '@/types/operations'
import { formatClock } from '@/utils/operationTime'
import { missingRequired } from '@/utils/reportSchema'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const store = useVehicleReportStore()
const steps = ['Besatzung', 'Zeiten', 'Atemschutz', 'Tätigkeit', 'Geräte', 'Absenden']
const step = ref(0)
const sending = ref(false)
const content = ref<HTMLElement | null>(null)
const stepBar = ref<HTMLElement | null>(null)
const night = ref(document.documentElement.classList.contains('app-dark'))
const report = computed(() => store.report)
const draft = computed(() => store.draft)

const STATES: Record<VehicleReportState, { icon: string; text: string }> = {
  saved: { icon: 'pi pi-check', text: 'Gespeichert' },
  saving: { icon: 'pi pi-spin pi-spinner', text: 'Speichert …' },
  pending: { icon: 'pi pi-clock', text: 'Auf dem Tablet gesichert' },
  offline: { icon: 'pi pi-wifi', text: 'Kein Netz, auf dem Tablet gesichert' },
  error: { icon: 'pi pi-exclamation-triangle', text: 'Nicht gespeichert' },
  conflict: { icon: 'pi pi-exclamation-triangle', text: 'Auf anderem Gerät geändert' },
}
const stateInfo = computed(() =>
  store.state === 'offline' && !store.stored ? { icon: 'pi pi-exclamation-triangle', text: 'Kein Netz, bitte Seite offen lassen' } : STATES[store.state],
)
const open = computed(() => {
  if (!report.value || !draft.value) return []
  const unnamed = draft.value.problems.some((problem) => !problem.done && problem.asset === null && !problem.text.trim())
  return [
    ...(draft.value.crew.length ? [] : ['Es ist noch niemand auf dem Fahrzeug eingetragen.']),
    ...missingRequired(report.value.schema, draft.value.answers).map((label) => `Noch offen: ${label}`),
    ...(unnamed ? ['Ein Mangel ist noch nicht beschrieben.'] : []),
  ]
})

const load = () => store.open(Number(route.params.id), Number(route.params.line))

function setCrew(crew: CrewEntry[]) {
  const seated = new Set(crew.map((entry) => entry.member))
  const respiratory = draft.value?.respiratory ?? []
  const remaining = respiratory.filter((entry) => seated.has(entry.member))
  store.change(remaining.length === respiratory.length ? { crew } : { crew, respiratory: remaining })
}
async function showAll(all: boolean) {
  await store.fetchCandidates(all).catch(() => { store.error = 'Die Namen anderer Abteilungen konnten nicht geladen werden.' })
}
async function submit() {
  sending.value = true
  await store.submit()
  sending.value = false
  content.value?.scrollTo?.({ top: 0 })
}
async function leave() {
  await store.save()
  await router.push({ name: 'operation-detail', params: { id: String(route.params.id) } })
}
const signOut = () => auth.logout()
const retry = () => void store.save()

watch(step, async () => {
  await nextTick()
  content.value?.focus()
  content.value?.scrollTo?.({ top: 0 })
  stepBar.value?.children[step.value]?.scrollIntoView?.({ block: 'nearest', inline: 'center' })
})
watch(night, (dark) => overrideDarkMode(dark))
onMounted(() => {
  window.addEventListener('online', retry)
  void load()
})
onBeforeUnmount(() => {
  window.removeEventListener('online', retry)
  overrideDarkMode(null)
  void store.save() // without a connection the store keeps trying while the app is open
})
</script>

<style scoped src="../../components/operations/organisms/vehicleReport.css"></style>
<style scoped>
.vehicle-report { display: flex; flex-direction: column; height: 100dvh; background: var(--jf-color-ground); color: var(--jf-color-text); }
.head { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1-5) var(--jf-space-2); padding: var(--jf-space-1-5) var(--jf-space-3); border-bottom: 1px solid var(--jf-color-border); background: var(--jf-color-card); }
.head__text { flex: 1 1 14rem; min-width: 0; }
.head h1 { margin: 0; font-size: var(--jf-text-xl); line-height: var(--jf-leading-tight); }
.head p, .state { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-md); }
.leave, .night { display: inline-flex; align-items: center; justify-content: center; gap: var(--jf-space-1); min-width: 3.5rem; min-height: 3.5rem; padding: 0 var(--jf-space-2); font-size: var(--jf-text-md); font-weight: var(--jf-weight-semibold); }
.body { flex: 1; min-height: 0; display: flex; }
.steps { flex: none; display: flex; flex-direction: column; gap: var(--jf-space-1); width: 13.5rem; padding: 1.25rem var(--jf-space-2); overflow-y: auto; }
.step { min-height: 4rem; padding: 0 var(--jf-space-2); font-size: var(--jf-text-lg); font-weight: var(--jf-weight-semibold); text-align: left; }
.content { flex: 1; min-width: 0; display: grid; gap: var(--jf-space-2); align-content: start; padding: 1.25rem var(--jf-space-3) var(--jf-space-3) var(--jf-space-1-5); overflow-y: auto; outline: none; }
.notice { display: grid; gap: var(--jf-space-1); margin: 0; padding: var(--jf-space-2); border-color: var(--jf-color-warning); }
.notice p { margin: 0; }
.notice--error { display: block; border-color: var(--jf-color-danger); color: var(--jf-color-danger); font-weight: var(--jf-weight-semibold); }
.notice__actions { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.notice input { min-height: 3rem; padding: 0 var(--jf-space-1-5); border: 1px solid var(--jf-color-text-muted); border-radius: var(--jf-radius-md); background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; }
.foot { display: flex; align-items: center; justify-content: space-between; gap: var(--jf-space-1-5); padding: 0.875rem var(--jf-space-3); border-top: 1px solid var(--jf-color-border); background: var(--jf-color-card); }
.foot__count { color: var(--jf-color-text-muted); font-size: 1.0625rem; }
.back, .next { min-height: 4rem; padding: 0 1.375rem; border-radius: var(--jf-radius-lg); font-size: var(--jf-text-lg); font-weight: var(--jf-weight-semibold); }
.next { min-width: 15rem; border: 0; background: var(--jf-color-primary); color: var(--jf-color-on-primary); font-family: inherit; font-weight: var(--jf-weight-bold); cursor: pointer; }
.next:disabled, .back:disabled { cursor: default; opacity: 0.5; }
.next:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
@media (max-width: 767px) {
  .head, .foot { padding-inline: var(--jf-space-2); }
  .head { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; gap: var(--jf-space-0-5) var(--jf-space-1); padding-block: var(--jf-space-1); }
  .head h1 { font-size: var(--jf-text-lg); }
  .head p, .state { font-size: var(--jf-text-sm); }
  .head p { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .state { grid-area: 2 / 2 / 3 / 4; }
  .leave, .night { min-width: 2.75rem; min-height: 2.75rem; padding: 0; }
  .night { grid-area: 1 / 3; }
  .night span, .foot__count { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
  .body { flex-direction: column; }
  .steps { flex-direction: row; width: auto; padding: var(--jf-space-1) var(--jf-space-2); overflow-x: auto; }
  .step { min-height: 2.75rem; font-size: var(--jf-text-sm); white-space: nowrap; }
  .content { padding: var(--jf-space-1) var(--jf-space-2) var(--jf-space-2); }
  .back, .next { min-height: 3.25rem; font-size: var(--jf-text-md); }
  .next { flex: 1; min-width: 0; }
}
</style>
