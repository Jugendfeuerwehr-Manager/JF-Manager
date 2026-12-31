<template>
  <AppPage class="adm-page report">
    <OverviewHeader title="Jahresmeldung">
      <template #subtitle>Zahlen für das Statistikportal der Deutschen Jugendfeuerwehr, Stichtag 31.12. Werte in derselben Reihenfolge wie im Portal; mit <i class="pi pi-copy" aria-hidden="true"></i> übernehmen.</template>
      <template #actions>
        <div class="report__controls">
          <AdmField input-id="r-department" label="Abteilung">
            <select id="r-department" v-model.number="departmentId" class="adm-input">
              <option v-for="department in departments.departments" :key="department.id" :value="department.id">{{ department.name }}</option>
            </select>
          </AdmField>
          <AdmField input-id="r-year" label="Berichtsjahr">
            <select id="r-year" v-model.number="year" class="adm-input">
              <option v-for="option in years" :key="option" :value="option">{{ option }}</option>
            </select>
          </AdmField>
        </div>
      </template>
    </OverviewHeader>

    <StateView v-if="!enabled" kind="empty" title="Die Jahresmeldung ist ausgeschaltet" message="Die Administration kann sie unter Einstellungen › Module wieder einschalten." />
    <template v-else>
    <p v-if="store.error" class="adm-page__error" role="alert">{{ store.error }}</p>
    <p v-if="store.loading && !data" class="adm-page__lead">Berechne …</p>

    <template v-if="data">
      <p v-if="data.organisation.org_kind === 'EA'" class="adm-page__lead">
        Diese Abteilung ist eine Einsatzabteilung. Eine Jahresmeldung an die Deutsche Jugendfeuerwehr ist für sie nicht nötig.
      </p>
      <p v-else-if="data.organisation.org_kind === 'SO'" class="adm-page__lead">
        Diese Abteilung ist weder Jugend- noch Einsatzabteilung. Eine Jahresmeldung an die Deutsche Jugendfeuerwehr ist für sie nicht nötig.
      </p>
      <section class="report__status" :data-ok="data.ok" aria-live="polite">
        <p class="report__verdict">
          <i :class="data.ok ? 'pi pi-check-circle' : 'pi pi-exclamation-triangle'" aria-hidden="true"></i>
          {{ data.ok ? 'Die Jahresmeldung ist plausibel.' : 'Die Jahresmeldung enthält Widersprüche.' }}
          <span v-if="isFinal" class="adm-badge" data-state="valid">Festgeschrieben {{ formatDate(store.report?.finalized_at) }}</span>
        </p>
        <ul v-if="!data.ok" class="report__checks">
          <li v-for="check in failedChecks" :key="check.rule">{{ check.message.replace('entspricht', 'entspricht nicht').replace('ergibt die', 'ergibt nicht die').replace('ergeben die', 'ergeben nicht die') }}</li>
        </ul>
        <p v-if="data.warnings.length" class="report__hint">
          {{ data.warnings.length }} Hinweise zu Mitgliedsdaten.
          <button type="button" class="report__link" @click="tab = 'warnings'">Anzeigen</button>
        </p>
        <div v-if="todo.length && !isFinal" class="report__todo">
          <p>Noch offen für das Portal:</p>
          <ul>
            <li v-for="entry in todo" :key="entry.text"><button type="button" class="report__link" @click="tab = entry.tab">{{ entry.text }}</button></li>
          </ul>
        </div>
        <div class="report__actions">
          <AdmButton icon="pi pi-file-excel" :loading="store.saving" @click="store.downloadXlsx(departmentId, year)">Excel</AdmButton>
          <AdmButton
            icon="pi pi-desktop"
            :loading="store.creatingSlides"
            aria-describedby="r-slides-hint"
            @click="store.downloadSlides(departmentId, year)"
          >
            Folien (PowerPoint)
          </AdmButton>
          <AdmButton
            v-if="canFinalize && !isFinal"
            variant="primary"
            icon="pi pi-lock"
            :disabled="!data.ok || !afterReferenceDate"
            :title="!afterReferenceDate ? 'Erst nach dem Stichtag möglich' : !data.ok ? 'Erst die Widersprüche klären' : ''"
            @click="finalize"
          >
            Festschreiben
          </AdmButton>
        </div>
        <p id="r-slides-hint" class="report__hint">
          Die Folien für euren Jahresbericht enthalten Diagramme und Notizen zum Vortragen, aber keine Namen.
        </p>
      </section>

      <nav class="adm-filters" aria-label="Bereiche der Jahresmeldung">
        <AdmButton v-for="entry in tabs" :key="entry.value" :aria-pressed="tab === entry.value" @click="tab = entry.value">
          {{ entry.label }}<template v-if="entry.count"> ({{ entry.count }})</template>
        </AdmButton>
      </nav>

      <section v-if="tab === 'members'" class="adm-table-wrap" aria-label="Mitglieder Berichtsjahr">
        <table class="adm-table report__table">
          <thead>
            <tr><th scope="col">Mitglieder Berichtsjahr</th><th scope="col">M</th><th scope="col">W</th><th scope="col">D</th><th scope="col">Gesamt</th><th scope="col"><span class="sr-only">Zeile kopieren</span></th></tr>
          </thead>
          <tbody>
            <GenderInputRow
              label="Anzahl Betreuer:innen"
              :hint="`(${data.suggestions.supervisors} Personen mit Rolle im JF-Manager)`"
              :counts="data.manual?.supervisors"
              :editable="editable"
              @change="save({ supervisors: $event })"
            />
            <ReportLine label="Anzahl Mitglieder" :row="data.members" strong />
            <ReportLine v-for="row in data.movements" :key="row.key" :label="`Anzahl ${row.label}`" :row="row" />
            <tr v-for="reason in data.exit_reasons" :key="reason.key" class="report__sub">
              <th scope="row">davon Grund: {{ reason.label }}</th>
              <td colspan="3"></td>
              <td><CopyValue :value="reason.total" /></td>
              <td></td>
            </tr>
          </tbody>
        </table>
        <p class="report__foot">
          Vorjahr ({{ year - 1 }}): {{ data.previous.m }} m · {{ data.previous.w }} w · {{ data.previous.d }} d =
          {{ data.previous.total }}
          <span class="report__hint">({{ data.previous.source === 'snapshot' ? 'festgeschriebene Meldung' : 'aus den Daten berechnet' }})</span>
          <template v-if="data.movement_details">
            · <button type="button" class="report__link" @click="tab = 'trace'">Wer zählt in welcher Zeile?</button>
          </template>
        </p>
      </section>

      <section v-else-if="tab === 'trace'" class="adm-card" aria-label="Nachweis der Zu- und Abgänge">
        <p v-if="!data.movement_details" class="adm-page__lead">
          Festgeschriebene Meldungen enthalten nur die Zahlen, keine Namen. Den Verlauf zeigt jedes Mitglied selbst.
        </p>
        <template v-else>
          <p class="adm-page__lead">
            Jede Zahl der Zu- und Abgänge mit dem Mitglied dahinter. Ändern lässt sie sich im Mitglied: Zugangs- und
            Abgangsart und Datum im Bearbeiten-Dialog, fehlende Gründe und falsche Einträge im Reiter „Mitgliedschaft“.
          </p>
          <div v-for="row in data.movements" :key="row.key" class="report__trace">
            <h2 class="report__trace-title">{{ row.label }} <span class="report__hint">({{ row.total }})</span></h2>
            <p v-if="!data.movement_details[row.key]?.length" class="report__hint">Keine.</p>
            <ul v-else class="report__trace-list">
              <li v-for="line in data.movement_details[row.key]" :key="`${line.member}-${line.date}-${line.event}`">
                <time :datetime="line.date">{{ formatDate(line.date) }}</time>
                <RouterLink :to="`/members/${line.member}`">{{ line.name }}</RouterLink>
                <span class="report__hint">{{ line.gender }}</span>
                <span v-if="line.exit_reason" class="report__hint">Grund: {{ EXIT_REASON_LABELS[line.exit_reason] }}</span>
                <span v-if="line.transfer" class="report__hint">Wechsel in eine andere Abteilung</span>
                <span v-if="line.source === 'implicit'" class="adm-badge" data-state="deferred" title="Kein Ereignis erfasst: die Meldung zählt das Datum aus den Mitgliedsdaten">
                  nur Datum, ohne Ereignis
                </span>
              </li>
            </ul>
          </div>
        </template>
      </section>

      <section v-else-if="tab === 'age'" class="adm-table-wrap" aria-label="Altersstruktur">
        <table class="adm-table report__table">
          <thead>
            <tr><th scope="col">Altersstruktur am 31.12.</th><th scope="col">M</th><th scope="col">W</th><th scope="col">D</th><th scope="col">Gesamt</th><th scope="col"><span class="sr-only">Zeile kopieren</span></th></tr>
          </thead>
          <tbody>
            <ReportLine v-for="row in data.age" :key="row.key" :label="`Anzahl mit Alter ${row.label}`" :row="row" />
            <GenderInputRow label="Anzahl der unter 27-Jährigen in der Einsatzabteilung" :counts="data.manual?.under_27" :editable="editable" @change="save({ under_27: $event })">
              <template v-if="editable">
                <span v-for="entry in store.report?.under_27_suggestions ?? []" :key="entry.department" class="report__suggestion">
                  {{ entry.name }}: {{ entry.m }} m · {{ entry.w }} w · {{ entry.d }} d
                  <button type="button" class="report__link" @click="save({ under_27: { m: entry.m, w: entry.w, d: entry.d, total: entry.total } })">übernehmen</button>
                </span>
              </template>
            </GenderInputRow>
          </tbody>
        </table>
        <p v-if="data.approximated_ages" class="report__foot report__hint">
          {{ data.approximated_ages }} anonymisierte ehemalige Mitglieder: Alter aus dem Geburtsjahr geschätzt.
        </p>
      </section>

      <ReportAnswers
        v-else-if="tab === 'activities' && data.activities"
        :answers="data.activities"
        :editable="editable"
        @answer="save({ answers: { ...data.manual.answers, ...$event } })"
      />

      <template v-else-if="tab === 'counts'">
        <ReportCounts
          v-if="data.activity_counts"
          :counts="data.activity_counts"
          :editable="editable"
          @count="save({ counts: { ...data.manual.counts, ...$event } })"
        />
        <section class="adm-card" aria-labelledby="own-numbers">
          <h2 id="own-numbers">Eigene Zahlen</h2>
          <p class="adm-page__lead">Fragt das Portal nicht ab. Sie erscheinen in euren Folien, z. B. „Euro beim Christbaumsammeln“.</p>
          <div v-for="(activity, index) in activities" :key="index" class="report__activity">
            <input v-model="activity.label" class="adm-input" :disabled="!editable" aria-label="Bezeichnung" @change="saveActivities" />
            <input v-model.number="activity.value" type="number" min="0" class="adm-input report__number" :disabled="!editable" aria-label="Wert" @change="saveActivities" />
            <AdmButton v-if="editable" variant="danger" icon="pi pi-times" aria-label="Entfernen" @click="removeActivity(index)" />
          </div>
          <AdmButton v-if="editable" icon="pi pi-plus" @click="activities.push({ label: '', value: 0 })">Zahl hinzufügen</AdmButton>
        </section>
      </template>

      <ReportServices
        v-else-if="tab === 'services'"
        :services="store.services"
        :loading="store.servicesLoading"
        :saving="store.saving"
        :editable="mayAssign"
        @assign="assign"
      />

      <p v-else-if="tab === 'activities'" class="adm-page__lead">Diese festgeschriebene Meldung stammt aus der Zeit vor den Aktivitäten.</p>

      <section v-else-if="tab === 'warnings'" class="adm-card" aria-label="Hinweise">
        <p v-if="!data.warnings.length" class="adm-page__lead">Keine Hinweise.</p>
        <ul class="report__warnings">
          <li v-for="(warning, index) in data.warnings" :key="index">
            <RouterLink :to="`/members/${warning.member}`">{{ warning.name }}</RouterLink>: {{ warning.message }}
          </li>
        </ul>
      </section>

      <section v-else class="adm-card" aria-label="Organisation">
        <form class="report__profile" @submit.prevent="saveProfile">
          <AdmField input-id="p-org" label="Organisations-ID (DJF)" hint="21 Zeichen, z. B. DE08215015001100001JF">
            <input id="p-org" v-model="profileDraft.djf_org_id" class="adm-input report__mono" maxlength="21" :disabled="!canEditProfile" />
          </AdmField>
          <AdmField input-id="p-kind" label="Art" hint="Wechselt ein Mitglied aus der Jugend in eine Einsatzabteilung, zählt das als „Abgang in die Einsatzabteilung“. Spielmannszug oder Altersabteilung sind sonstige Abteilungen und ändern daran nichts.">
            <select id="p-kind" v-model="profileDraft.org_kind" class="adm-input" :disabled="!canEditProfile">
              <option value="JF">Jugendfeuerwehr</option>
              <option value="KF">Kinderfeuerwehr</option>
              <option value="EA">Einsatzabteilung</option>
              <option value="SO">Sonstige Abteilung (z. B. Spielmannszug)</option>
            </select>
          </AdmField>
          <AdmField input-id="p-founded" label="Gegründet am">
            <input id="p-founded" v-model="profileDraft.founded_on" type="date" class="adm-input" :disabled="!canEditProfile" />
          </AdmField>
          <fieldset class="report__categories">
            <legend>Als Mitglied zählen</legend>
            <label v-for="(label, value) in COUNTED" :key="value">
              <input v-model="profileDraft.include_status_categories" type="checkbox" class="adm-check" :value="value" :disabled="!canEditProfile" />
              {{ label }}
            </label>
          </fieldset>
          <AdmButton v-if="canEditProfile" variant="primary" type="submit" icon="pi pi-check" :loading="store.saving">Speichern</AdmButton>
        </form>
      </section>
    </template>
    </template>
  </AppPage>
</template>

<script setup lang="ts">
import AppPage from '@/components/layout/AppPage.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import { computed, defineComponent, h, onMounted, reactive, ref, watch, type PropType } from 'vue'
import AdmButton from '@/components/admissions/atoms/AdmButton.vue'
import AdmField from '@/components/admissions/atoms/AdmField.vue'
import '@/components/admissions/atoms/admInput.css'
import '@/components/admissions/atoms/admPage.css'
import StateView from '@/components/common/StateView.vue'
import CopyValue from '@/components/membership/atoms/CopyValue.vue'
import GenderInputRow from '@/components/membership/molecules/GenderInputRow.vue'
import ReportAnswers from '@/components/membership/organisms/ReportAnswers.vue'
import ReportCounts from '@/components/membership/organisms/ReportCounts.vue'
import ReportServices from '@/components/membership/organisms/ReportServices.vue'
import { useAnnualReportModule } from '@/composables/useAnnualReportModule'
import { useAnnualReportStore } from '@/stores/annualReport'
import { useAuthStore } from '@/stores/auth'
import { useDepartmentsStore } from '@/stores/departments'
import { EXIT_REASON_LABELS, type GenderCounts, type ReportManual, type StatisticsProfile } from '@/types/membership'
import type { ReportCategory, Service } from '@/types/servicebook'
import { askConfirmation } from '@/utils/confirmation'
import { hasPermInDepartment } from '@/utils/exportPermission'
import { reportYears } from '@/utils/reportPeriod'

const GENDERS = ['m', 'w', 'd'] as const
/** The first four are the pages of the portal; the others help to get there. */
const TABS = [
  { value: 'members', label: 'Mitglieder' },
  { value: 'age', label: 'Altersstruktur' },
  { value: 'activities', label: 'Aktivitäten' },
  { value: 'counts', label: 'Aktivitäten Anzahl' },
  { value: 'services', label: 'Dienste zuordnen' },
  { value: 'trace', label: 'Nachweis' },
  { value: 'warnings', label: 'Hinweise' },
  { value: 'profile', label: 'Organisation' }
] as const
type Tab = (typeof TABS)[number]['value']
const COUNTED = { trial: 'Probezeit / Anwärter', active: 'Aktiv', passive: 'Passiv' }

const ReportLine = defineComponent({
  props: { label: { type: String, required: true }, row: { type: Object as PropType<GenderCounts>, required: true }, strong: Boolean },
  setup(props) {
    return () =>
      h('tr', { class: props.strong ? 'report__strong' : '' }, [
        h('th', { scope: 'row' }, props.label),
        ...GENDERS.map((gender) => h('td', [h(CopyValue, { value: props.row[gender] })])),
        h('td', [h(CopyValue, { value: props.row.total })]),
        h('td', [h(CopyValue, { row: GENDERS.map((gender) => props.row[gender]) })])
      ])
  }
})

const store = useAnnualReportStore()
const { enabled } = useAnnualReportModule()
const auth = useAuthStore()
const departments = useDepartmentsStore()

const now = new Date()
const departmentId = ref<number>(departments.activeDepartmentId ?? departments.departments[0]?.id ?? 0)
// Reports are due early in the following year; until March the previous year is the one to report.
const year = ref(now.getMonth() < 3 ? now.getFullYear() - 1 : now.getFullYear())
const years = reportYears(now)
const tab = ref<Tab>('members')
const activities = ref<{ label: string; value: number }[]>([])
const profileDraft = reactive<Omit<StatisticsProfile, 'id' | 'department'>>({
  djf_org_id: '',
  org_kind: 'JF',
  founded_on: null,
  include_status_categories: ['trial', 'active']
})

const data = computed(() => store.report?.data ?? null)
const isFinal = computed(() => store.report?.state === 'final')
const failedChecks = computed(() => data.value?.checks.filter((check) => !check.ok) ?? [])
const afterReferenceDate = computed(() => new Date() > new Date(`${year.value}-12-31T23:59:59`))
const canEdit = computed(() => auth.hasPerm('membership.change_annualreport'))
const editable = computed(() => canEdit.value && !isFinal.value)
const canFinalize = computed(() => auth.hasPerm('membership.finalize_annualreport'))
const canEditProfile = computed(() => auth.hasPerm('membership.change_statisticsprofile') || auth.hasPerm('membership.add_statisticsprofile'))

const formatDate = (iso?: string | null) => (iso ? new Date(iso).toLocaleDateString('de-DE') : '')

const seesServices = computed(() => hasPermInDepartment(auth.user, 'servicebook.view_service', departmentId.value))
/** A service of the whole organisation is changed by those who look after all departments. */
function mayAssign(service: Service) {
  if (isFinal.value) return false
  if (service.department == null) return auth.isOrgWide && auth.hasPerm('servicebook.change_service')
  return hasPermInDepartment(auth.user, 'servicebook.change_service', service.department)
}

const tabs = computed(() => {
  const counts: Partial<Record<Tab, number>> = { warnings: data.value?.warnings.length }
  if (!isFinal.value) counts.services = data.value?.open?.services
  return TABS.filter((entry) => entry.value !== 'services' || (seesServices.value && !isFinal.value))
    .map((entry) => ({ ...entry, count: counts[entry.value] ?? 0 }))
})

/** What is still missing before the numbers can go into the portal. */
const todo = computed<{ tab: Tab; text: string }[]>(() => {
  const open = data.value?.open
  if (!open) return []
  const some = (count: number, one: string, many: string) => (count === 1 ? `1 ${one}` : `${count} ${many}`)
  return [
    { count: open.supervisors, tab: 'members' as const, text: 'Anzahl der Betreuer:innen' },
    { count: open.under_27, tab: 'age' as const, text: 'Unter 27-Jährige in der Einsatzabteilung' },
    { count: open.services, tab: seesServices.value ? 'services' as const : 'counts' as const, text: some(open.services, 'Dienst ohne Zuordnung', 'Dienste ohne Zuordnung') },
    { count: open.activities, tab: 'activities' as const, text: some(open.activities, 'Frage unter „Aktivitäten“', 'Fragen unter „Aktivitäten“') },
    { count: open.activity_counts, tab: 'counts' as const, text: some(open.activity_counts, 'Wert unter „Aktivitäten Anzahl“', 'Werte unter „Aktivitäten Anzahl“') }
  ].filter((entry) => entry.count)
})

function load() {
  if (!enabled.value || !departmentId.value) return
  store.load(departmentId.value, year.value)
  if (seesServices.value) store.loadServices(departmentId.value, year.value)
}

function assign(ids: number[], category: ReportCategory | '') {
  store.assignServices(departmentId.value, year.value, ids, { report_category: category }).catch(() => undefined)
}

async function save(manual: ReportManual) {
  if (!editable.value) return
  await store.saveManual(departmentId.value, year.value, manual).catch(() => undefined)
}

const saveActivities = () => save({ activities: activities.value.filter((activity) => activity.label.trim()) })

function removeActivity(index: number) {
  activities.value.splice(index, 1)
  saveActivities()
}

async function finalize() {
  if (!await askConfirmation({
    header: `Jahresmeldung ${year.value} festschreiben?`,
    message: `${todo.value.length ? `Noch offen: ${todo.value.map((entry) => entry.text).join(', ')}. ` : ''}Die Zahlen werden versiegelt und ändern sich danach nicht mehr.`,
    acceptLabel: 'Festschreiben',
    danger: true,
  })) return
  await store.finalize(departmentId.value, year.value).catch(() => undefined)
}

async function saveProfile() {
  await store.saveProfile(departmentId.value, { ...profileDraft }).catch(() => undefined)
  // The member form reads the kind of the department from the list.
  await departments.fetchDepartments()
  load()
}

watch(data, (value) => {
  if (!value) return
  activities.value = (value.manual?.activities ?? []).map((activity) => ({ ...activity }))
})
watch(
  () => store.profile,
  (profile) => {
    Object.assign(profileDraft, {
      djf_org_id: profile?.djf_org_id ?? '',
      org_kind: profile?.org_kind ?? 'JF',
      founded_on: profile?.founded_on ?? null,
      include_status_categories: [...(profile?.include_status_categories ?? ['trial', 'active'])]
    })
  }
)
watch([departmentId, year, enabled], load)
onMounted(load)
</script>

<style scoped>
.report__controls {
  display: flex;
  gap: var(--jf-space-1);
}

.report__status {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-1);
  padding: var(--jf-space-1-5) var(--jf-space-2);
  border-radius: var(--jf-radius-lg);
  background: var(--jf-color-danger-surface);
  color: var(--jf-color-danger);
}

.report__status[data-ok='true'] {
  background: var(--jf-color-success-surface);
  color: var(--jf-color-success);
}

.report__verdict {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--jf-space-1);
  margin: 0;
  font-weight: var(--jf-weight-semibold);
}

.report__checks {
  margin: 0;
  padding-left: 1.2rem;
}

.report__actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--jf-space-1);
}

.report__hint {
  margin: 0;
  font-size: var(--jf-text-sm);
  font-weight: normal;
  color: var(--jf-color-text-muted);
}

.report__link {
  border: 0;
  background: none;
  color: inherit;
  font: inherit;
  text-decoration: underline;
  cursor: pointer;
}

.report__table td {
  white-space: nowrap;
}

.report__table :deep(.report__strong) th,
.report__table :deep(.report__strong) td {
  font-weight: var(--jf-weight-bold);
}

.report__sub th {
  padding-left: var(--jf-space-4);
  font-weight: normal;
}

.report__number {
  width: 5.5rem;
}

.report__foot {
  margin: 0;
  padding: var(--jf-space-1) var(--jf-space-1-5);
}

.report__activity {
  display: flex;
  align-items: center;
  gap: var(--jf-space-1);
  margin-bottom: var(--jf-space-1);
}

.report__trace + .report__trace {
  margin-top: var(--jf-space-2);
}

.report__trace-title {
  margin: 0 0 var(--jf-space-1);
  font-size: 1rem;
  font-weight: var(--jf-weight-semibold);
}

.report__trace-list {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-0-5);
  margin: 0;
  padding: 0;
  list-style: none;
}

.report__trace-list li {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--jf-space-1);
}

.report__trace-list time {
  min-width: 6rem;
  font-variant-numeric: tabular-nums;
}

.report__warnings {
  margin: 0;
  padding-left: 1.2rem;
}

.report__profile {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-1-5);
  max-width: 32rem;
}

.report__categories {
  display: flex;
  flex-wrap: wrap;
  gap: var(--jf-space-2);
  margin: 0;
  padding: var(--jf-space-1);
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-md);
}

.report__categories label {
  display: flex;
  align-items: center;
  gap: var(--jf-space-0-5);
  min-height: var(--jf-touch-target, 44px);
}

.report__mono {
  font-family: var(--jf-font-mono);
}

.report__todo {
  color: var(--jf-color-text);
}

.report__todo p {
  margin: 0;
}

.report__todo ul {
  display: flex;
  flex-wrap: wrap;
  gap: 0 var(--jf-space-2);
  margin: 0;
  padding: 0;
  list-style: none;
}

.report__todo button {
  min-height: var(--jf-touch-target, 44px);
  padding: 0;
  text-align: left;
}

.report__suggestion {
  display: block;
  font-weight: normal;
}

.report__suggestion button {
  min-height: var(--jf-touch-target, 44px);
}
</style>
