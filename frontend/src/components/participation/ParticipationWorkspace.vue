<script setup lang="ts">
/**
 * Who comes? Members and staff of one exercise with their answers, recording, "Um Rückmeldung
 * bitten" and, where places are assigned, the assignment. A page of its own next to the plan.
 */
import { computed, nextTick, ref, watch } from 'vue'
import Button from 'primevue/button'
import SegmentedControl from '@/components/common/SegmentedControl.vue'
import StateView from '@/components/common/StateView.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import { useAnswerRecording, type AnswerKind } from '@/composables/useAnswerRecording'
import { useClientConfiguration } from '@/composables/useClientConfiguration'
import { useMobile } from '@/composables/useMobile'
import { useParticipationStore } from '@/stores/participation'
import { useStaffResponsesStore } from '@/stores/staffResponses'
import type { ReasonCategory, ResponseRequestResult } from '@/api/participation'
import { askConfirmation } from '@/utils/confirmation'
import { formatDeadline } from '@/utils/portalSessions'
import AnswerList from './AnswerList.vue'
import AssignmentBoard from './AssignmentBoard.vue'
import AudienceCards, { type AudienceCard } from './AudienceCards.vue'
import { memberRows, sectionTitles, staffRows, type Answer, type AnswerRow } from './answerRows'
import { deadlineText, summaryRows, type SettingsKey } from './participationSummary'

const props = defineProps<{ sessionId: number, canManage: boolean }>()

const store = useParticipationStore()
const staffStore = useStaffResponsesStore()
const { configuration } = useClientConfiguration()
// The side column needs a wide screen; below, the most important action stays at the bottom edge.
const { isMobile: isNarrow } = useMobile(1024)
const { recorded, problem, record, clear } = useAnswerRecording()

const data = computed(() => (store.sessionId === props.sessionId ? store.registrations : null))
const config = computed(() => (store.sessionId === props.sessionId ? store.config : null))
const staff = computed(() => (staffStore.sessionId === props.sessionId ? staffStore.data : null))

const chosenKind = ref<AnswerKind | null>(null)
const view = ref<'board' | 'people'>('board')
const expanded = ref<number | null>(null)
const wish = ref<number | null>(null)

async function load(id: number) {
  chosenKind.value = null
  view.value = 'board'
  expanded.value = null
  askResult.value = null
  clear()
  void staffStore.load(id)
  void store.loadConfig(id)
  await store.loadRegistrations(id)
  // Opening the answers marks new ones as seen (calendar, switch, inbox).
  if (data.value) void store.markSeen(id)
}

// ── Groups ──
const members = computed(() => (data.value ? memberRows(data.value) : []))
const people = computed(() => (staff.value ? staffRows(staff.value) : []))
const countOf = (rows: AnswerRow[], group: AnswerRow['group']) => rows.filter(row => row.group === group).length

function openNote(open: number, total: number) {
  if (total === 0) return { note: 'niemand gefragt', pending: false }
  return open === 0 ? { note: 'alle haben geantwortet', pending: false } : { note: `${open} ohne Antwort`, pending: true }
}
const memberCard = computed<AudienceCard<AnswerKind> | null>(() => {
  if (!data.value) return null
  const { mode, counts } = data.value
  const total = members.value.filter(row => row.group !== 'other' && row.group !== 'unfit').length
  const base = { key: 'members' as const, title: 'Teilnehmende', ...openNote(countOf(members.value, 'open'), total) }
  if (mode === 'opt_out') {
    return { ...base, value: counts.seated + (counts.expected ?? 0), unit: `von ${total} eingeplant` }
  }
  const places = counts.max_participants === null ? '' : `von ${counts.max_participants} Plätzen `
  if (mode === 'assignment') return { ...base, value: counts.seated, unit: `${places}zugeteilt` }
  return { ...base, value: counts.seated, unit: `${places}angemeldet` }
})
const staffCard = computed<AudienceCard<AnswerKind> | null>(() => {
  if (!staff.value) return null
  const { counts, request } = staff.value
  if (!request && counts.yes + counts.no === 0) return null
  return { key: 'staff', title: configuration.staff_label, value: counts.yes, unit: `von ${counts.total} zugesagt`, ...openNote(counts.open, counts.total) }
})
const cards = computed(() => [memberCard.value, staffCard.value].filter((card): card is AudienceCard<AnswerKind> => !!card))
const kind = computed<AnswerKind>({
  get() {
    if (!staffCard.value) return 'members'
    // Members cannot see a restricted service, so there the staff come first.
    return chosenKind.value ?? (staff.value?.restricted ? 'staff' : 'members')
  },
  set(value) { chosenKind.value = value; expanded.value = null },
})
const rows = computed(() => (kind.value === 'staff' ? people.value : members.value))
const titles = computed(() => sectionTitles(kind.value, data.value?.mode ?? null))

const isAssignment = computed(() => kind.value === 'members' && data.value?.mode === 'assignment')
const showBoard = computed(() => isAssignment.value && view.value === 'board')
const VIEWS = [{ value: 'board' as const, label: 'Zuteilung' }, { value: 'people' as const, label: 'Alle Personen' }]

// ── Recording ──
const mayManage = computed(() => (kind.value === 'staff' ? !!staff.value?.can_manage : props.canManage))
const begun = computed(() => !!data.value && new Date(`${data.value.session.date}T${data.value.session.start_time}`) <= new Date())
const editable = computed(() => mayManage.value && data.value?.session.status === 'published' && !begun.value)
/** Why nothing can be recorded, for people who otherwise could. */
const lockedText = computed(() => {
  if (!data.value || !mayManage.value || editable.value) return null
  if (data.value.session.status === 'draft') return 'Rückmeldungen sind möglich, sobald die Übung veröffentlicht ist.'
  if (data.value.session.status === 'cancelled') return 'Die Übung ist abgesagt.'
  return 'Die Übung hat begonnen. Wer da ist, wird im Dienstbuch erfasst.'
})
const busyId = computed(() => (kind.value === 'staff' ? staffStore.busyUser : store.busyMember))
const askWish = computed(() => isAssignment.value && editable.value && !!data.value?.slots?.length)

function onAnswer(row: AnswerRow, answer: Answer, reason: ReasonCategory = '', note = '') {
  const slot = askWish.value && answer === 'yes' ? { slot: wish.value } : {}
  void record(kind.value, row, { answer, reason, note, ...slot })
}
async function giveReason() {
  if (!recorded.value) return
  const { id } = recorded.value
  expanded.value = id
  await nextTick()
  document.querySelector(`[data-answer="${id}"]`)?.scrollIntoView({ block: 'center', behavior: 'smooth' })
}

// ── "Um Rückmeldung bitten" (NOTIF-02.3) ──
const openCount = computed(() => rows.value.filter(row => row.askable).length)
const asking = computed(() => (kind.value === 'staff' ? staffStore.asking : store.requesting))
const canAsk = computed(() => editable.value && (kind.value === 'members' ? config.value?.portal_visible !== false : !!staff.value?.request))
const lastAsked = computed(() => (kind.value === 'staff' ? staff.value?.requested_at : config.value?.response_requested_at) ?? null)
const askLabel = computed(() => (openCount.value === 1 ? '1 Person um Rückmeldung bitten' : `${openCount.value} um Rückmeldung bitten`))
const askResult = ref<string | null>(null)

function askedText({ asked, without_account: offline }: ResponseRequestResult): string {
  const text = `${asked === 1 ? 'Eine Person wurde' : `${asked} Personen wurden`} um Rückmeldung gebeten.`
  if (!offline) return text
  return `${text} ${offline === 1 ? 'Eine Person hat' : `${offline} Personen haben`} kein Portalkonto: bitte persönlich fragen und hier erfassen.`
}
async function ask() {
  const confirmed = await askConfirmation({
    header: 'Um Rückmeldung bitten?',
    message: `${openCount.value === 1 ? 'Eine Person ohne Antwort bekommt' : `${openCount.value} Personen ohne Antwort bekommen`} eine Nachricht im Portal, per E-Mail und Push.${lastAsked.value ? ` Zuletzt gebeten: ${formatDeadline(lastAsked.value)} Uhr.` : ''}`,
    acceptLabel: 'Nachricht senden',
  })
  if (!confirmed) return
  clear()
  askResult.value = null
  const { result, message } = kind.value === 'staff' ? await staffStore.ask() : await store.requestResponse()
  if (!result) {
    problem.value = message ?? 'Die Bitte um Rückmeldung konnte nicht versendet werden.'
    return
  }
  askResult.value = askedText(result)
}

const settingsRoute = (section?: SettingsKey) => ({
  name: 'training-participation-settings', params: { id: props.sessionId }, query: section ? { section } : {},
})

watch(() => props.sessionId, id => { void load(id) }, { immediate: true })
</script>

<template>
  <div class="workspace">
    <StateView v-if="!data && store.registrationsError" kind="error" :message="store.registrationsError" @retry="load(sessionId)" />
    <StateView v-else-if="!data" kind="loading" title="Teilnahme wird geladen …" />
    <template v-else>
      <div class="workspace__main">
        <AudienceCards v-model="kind" :cards="cards" />

        <router-link v-if="isNarrow && config" :to="settingsRoute()" class="workspace__settings">
          <i class="pi pi-sliders-h" aria-hidden="true"></i>
          <span>{{ deadlineText(config) }}</span>
          <strong>Einstellungen</strong>
          <i class="pi pi-chevron-right" aria-hidden="true"></i>
        </router-link>

        <p v-if="config?.restricted && kind === 'members'" class="workspace__hint"><i class="pi pi-eye-slash" aria-hidden="true"></i> Mitglieder und Eltern sehen diese Übung nicht.</p>
        <p v-if="lockedText" class="workspace__hint" role="status"><i class="pi pi-info-circle" aria-hidden="true"></i> {{ lockedText }}</p>
        <p v-if="store.registrationsError && kind === 'members'" class="workspace__error" role="alert"><i class="pi pi-exclamation-circle" aria-hidden="true"></i> {{ store.registrationsError }}</p>
        <p v-if="staffStore.error && (kind === 'staff' || !staff)" class="workspace__error" role="alert"><i class="pi pi-exclamation-circle" aria-hidden="true"></i> {{ staffStore.error }}</p>
        <p v-if="problem" class="workspace__error" role="alert"><i class="pi pi-exclamation-circle" aria-hidden="true"></i> {{ problem }}</p>
        <p v-if="askResult" class="workspace__info" role="status"><i class="pi pi-check-circle" aria-hidden="true"></i> {{ askResult }}</p>

        <SegmentedControl v-if="isAssignment" class="workspace__views" v-model="view" :options="VIEWS" label="Ansicht der Bewerbungen" />
        <AssignmentBoard v-if="showBoard" :session-id="sessionId" :can-manage="editable" @published="store.loadRegistrations(sessionId)" />
        <template v-else>
          <div v-if="kind === 'members' && data.mode === 'opt_in' && (data.staffing?.required || data.counts.min_participants)" class="workspace__badges">
            <StatusBadge v-if="data.staffing?.required" :label="data.staffing.text" :severity="data.staffing.met ? 'success' : 'warning'" :icon="data.staffing.met ? 'pi pi-check-circle' : 'pi pi-exclamation-triangle'" />
            <span v-else>Mindestens {{ data.counts.min_participants }}{{ data.counts.seated < (data.counts.min_participants ?? 0) ? ', noch nicht erreicht' : ', erreicht' }}</span>
          </div>
          <div v-if="askWish" class="workspace__wish">
            <label for="answer-wish">Neue Bewerbungen erfassen für</label>
            <select id="answer-wish" v-model="wish">
              <option :value="null">Beliebige passende Position</option>
              <option v-for="slot in data.slots" :key="slot.id" :value="slot.id">{{ slot.label }}</option>
            </select>
          </div>
          <p v-if="data.truncated && kind === 'members'" class="workspace__hint" role="status">Die Zielgruppe ist sehr groß. Es werden nicht alle Personen aufgeführt.</p>
          <p v-if="!rows.length" class="workspace__hint">{{ kind === 'staff' ? 'Niemand ist ausgewählt. In den Einstellungen legst du fest, wer gefragt wird.' : 'Zur Zielgruppe dieser Übung gehört noch niemand.' }}</p>
          <AnswerList v-else v-model:expanded="expanded" :rows="rows" :titles="titles" :editable="editable" :busy-id="busyId" :with-note="kind === 'members'" @answer="onAnswer" />
        </template>

        <div v-if="!showBoard && (recorded || (isNarrow && canAsk && openCount > 0))" class="workspace__foot">
          <div v-if="recorded" class="workspace__undo" role="status">
            <span>{{ recorded.text }}</span>
            <button type="button" class="workspace__close" aria-label="Hinweis schließen" @click="clear"><i class="pi pi-times" aria-hidden="true"></i></button>
            <button v-if="recorded.asksReason" type="button" @click="giveReason">Grund angeben</button>
            <button v-if="recorded.correction" type="button" :disabled="busyId !== null" @click="recorded.correction.run()">{{ recorded.correction.label }}</button>
          </div>
          <Button v-if="isNarrow && canAsk && openCount > 0" :label="askLabel" icon="pi pi-megaphone" class="workspace__ask" :loading="asking" @click="ask" />
        </div>
      </div>

      <aside v-if="!isNarrow" class="workspace__aside">
        <section v-if="canAsk" class="workspace__card" aria-labelledby="ask-title">
          <h2 id="ask-title">Rückmeldungen</h2>
          <p>{{ openCount === 0 ? 'Alle haben geantwortet.' : openCount === 1 ? 'Eine Person hat noch nicht geantwortet.' : `${openCount} Personen haben noch nicht geantwortet.` }}</p>
          <Button v-if="openCount > 0" :label="askLabel" icon="pi pi-megaphone" :loading="asking" @click="ask" />
          <p v-if="lastAsked" class="workspace__small">Zuletzt gebeten: {{ formatDeadline(lastAsked) }} Uhr</p>
        </section>
        <section v-if="config" class="workspace__card" aria-labelledby="settings-title">
          <h2 id="settings-title">Einstellungen</h2>
          <ul>
            <li v-for="row in summaryRows(config, configuration.staff_label)" :key="row.key">
              <router-link :to="settingsRoute(row.key)"><span><small>{{ row.label }}</small>{{ row.value }}</span><i class="pi pi-chevron-right" aria-hidden="true"></i></router-link>
            </li>
          </ul>
          <router-link :to="settingsRoute()" class="workspace__all">Alle Einstellungen {{ canManage ? 'bearbeiten' : 'ansehen' }}</router-link>
        </section>
      </aside>
    </template>
  </div>
</template>

<style scoped>
/* Above the navigation at the bottom of the phone (AppLayout). */
.workspace { --participation-bottom: 0px; display: grid; grid-template-columns: minmax(0, 1fr) 20rem; gap: var(--jf-space-3); align-items: start; padding: var(--jf-space-3); }
.workspace__main { display: grid; gap: var(--jf-space-2); min-width: 0; }
.workspace__main > p { margin: 0; }
.workspace__hint { color: var(--jf-color-text-muted); }
.workspace__error { color: var(--jf-color-danger); }
.workspace__settings { display: flex; align-items: center; gap: var(--jf-space-1); min-height: 48px; padding: var(--jf-space-0-5) var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); text-decoration: none; }
.workspace__settings span { flex: 1; min-width: 0; }
.workspace__settings strong { color: var(--jf-color-primary); }
.workspace__badges { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.workspace__wish { display: grid; gap: var(--jf-space-0-5); font-size: var(--jf-text-sm); }
.workspace__wish select { min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-sm); background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; width: 100%; max-width: 24rem; }
.workspace__views { justify-self: start; }
.workspace__foot { position: sticky; bottom: calc(var(--participation-bottom) + var(--jf-space-1)); z-index: 4; display: grid; gap: var(--jf-space-1); }
.workspace__undo { display: flex; flex-wrap: wrap; align-items: center; gap: 0 var(--jf-space-1); min-height: 48px; padding: 0 var(--jf-space-0-5) 0 var(--jf-space-2); border-radius: var(--jf-radius-md); background: var(--jf-color-text); color: var(--jf-color-card); box-shadow: var(--jf-shadow-lg); }
.workspace__undo span { flex: 1 1 10rem; min-width: 0; padding: var(--jf-space-1) 0; }
.workspace__undo button { min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1); border: 0; background: transparent; color: inherit; font: inherit; font-weight: var(--jf-weight-bold); text-decoration: underline; cursor: pointer; }
.workspace__undo .workspace__close { order: 1; min-width: var(--jf-touch-target); text-decoration: none; }
.workspace__undo button:focus-visible { outline: 2px solid currentcolor; outline-offset: -4px; }
.workspace__ask { width: 100%; min-height: 48px; box-shadow: var(--jf-shadow-lg); }
.workspace__aside { position: sticky; top: calc(var(--topbar-height, 64px) + var(--jf-space-2)); display: grid; gap: var(--jf-space-2); }
.workspace__card { display: grid; gap: var(--jf-space-1); padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
.workspace__card h2 { margin: 0; font-size: var(--jf-text-md); }
.workspace__card p { margin: 0; }
.workspace__card :deep(.p-button) { min-height: var(--jf-touch-target); }
.workspace__small { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.workspace__card ul { margin: 0; padding: 0; list-style: none; }
.workspace__card li { border-bottom: 1px solid var(--jf-color-border); }
.workspace__card li a { display: flex; align-items: center; gap: var(--jf-space-1); min-height: 48px; padding: var(--jf-space-1) 0; color: var(--jf-color-text); font-size: var(--jf-text-sm); text-decoration: none; }
.workspace__card li span { flex: 1; display: grid; min-width: 0; overflow-wrap: anywhere; }
.workspace__card small { color: var(--jf-color-text-muted); }
.workspace__card li i { color: var(--jf-color-text-muted); font-size: 0.75rem; }
.workspace__card a:hover { color: var(--jf-color-primary); }
.workspace__all { display: flex; align-items: center; min-height: var(--jf-touch-target); color: var(--jf-color-primary); font-weight: var(--jf-weight-semibold); }
@media (max-width: 1023.98px) {
  .workspace { --participation-bottom: calc(61px + env(safe-area-inset-bottom, 0px)); grid-template-columns: minmax(0, 1fr); padding: var(--jf-space-1) var(--jf-space-2) var(--jf-space-2); }
}
@media (max-width: 767.98px) {
  .workspace__views { justify-self: stretch; }
  /* Text and closing first, the ways to correct it below. */
  .workspace__undo span { flex-basis: calc(100% - 4rem); }
  .workspace__undo .workspace__close { order: 0; }
}
</style>
