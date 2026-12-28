import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import type { RouteLocationRaw } from 'vue-router'
import { accidentsApi } from '@/api/accidents'
import { awardsApi } from '@/api/awards'
import { equipmentApi } from '@/api/equipment'
import { operationsApi } from '@/api/operations'
import { readinessApi } from '@/api/readiness'
import { servicebookApi } from '@/api/servicebook'
import { moduleEnabled } from '@/composables/useClientConfiguration'
import { useAuthStore } from '@/stores/auth'
import { useOperationsStore } from '@/stores/operations'
import { toIsoDate } from '@/utils/calendarLayout'
import { formatDay } from '@/utils/equipmentDue'

/** One thing to do in a switched-on module, with the list it leads to. */
export interface FireTile {
  key: string
  module: string
  value: number
  label: string
  hint?: string
  link: string
  to: RouteLocationRaw
  tone: 'warning' | 'danger' | 'neutral'
}
/** `at` sorts and is an ISO date, with a time where there is one. */
export interface FireDate { key: string; at: string; title: string; kind: string; to: RouteLocationRaw }

interface FireState { found: Record<string, FireTile>; dates: FireDate[]; afterUse: number }
const emptyState = (): FireState => ({ found: {}, dates: [], afterUse: 0 })

const ORDER = ['equipment', 'readiness', 'submissions', 'accidents', 'briefings', 'awards']
const AHEAD_DAYS = 14
const MAX_DATES = 6
const AFTER_USE = 'Nach Einsatz prüfen'
const some = (count: number, one: string, many: string) => (count ? `${count} ${count === 1 ? one : many}` : '')
const join = (parts: string[], by = ' · ') => parts.filter(Boolean).join(by)

/** "Feuerwehr heute": a source that fails or has nothing to do stays away, the dashboard has its own error notice. */
export const useFireTodayStore = defineStore('fireToday', () => {
  const operations = useOperationsStore()
  const auth = useAuthStore()
  const state = ref(emptyState())
  const running = computed(() => (moduleEnabled('operations') ? operations.running : []))
  const tiles = computed(() => ORDER.map((key) => state.value.found[key]).filter((tile): tile is FireTile => Boolean(tile)))
  const dates = computed(() => [...state.value.dates].sort((a, b) => a.at.localeCompare(b.at)).slice(0, MAX_DATES))
  const afterUse = computed(() => state.value.afterUse)
  const afterUseLink = { name: 'equipment-due', query: { bucket: 'all', type: AFTER_USE } }
  const until = () => toIsoDate(new Date(Date.now() + AHEAD_DAYS * 86_400_000))

  async function loadOperations() {
    if (moduleEnabled('operations') && auth.hasPerm('operations.view_operation')) await operations.fetchList()
  }

  async function loadEquipment(into: FireState) {
    if (!moduleEnabled('equipment') || !auth.hasPerm('equipment.view_assetinspection')) return
    const { data } = await equipmentApi.overview()
    if (!data.can_see_dues) return
    const count = (key: string) => data.todos.find((todo) => todo.key === key)?.count ?? 0
    const overdue = count('overdue'), soon = count('7'), broken = count('broken')
    into.afterUse = count('after_use')
    if (!overdue && !soon && !broken) return
    const dues = overdue + soon
    into.found.equipment = {
      key: 'equipment', module: 'Geräte & PSA', value: dues || broken, tone: overdue ? 'danger' : 'warning',
      label: dues ? (dues === 1 ? 'Prüfung fällig' : 'Prüfungen fällig') : 'defekt',
      hint: dues ? join([overdue ? `${overdue} überfällig` : '', soon ? `${soon} in den nächsten 7 Tagen` : '', broken ? `${broken} defekt` : '']) : undefined,
      link: dues ? 'Prüffristen' : 'Bestand', to: { name: dues ? 'equipment-due' : 'equipment-stock' },
    }
  }

  async function loadPlannedChecks(into: FireState) {
    if (!moduleEnabled('equipment') || !auth.hasPerm('equipment.view_asset')) return
    const { data } = await equipmentApi.packages()
    const last = until()
    for (const entry of data.packages) {
      if (!entry.planned_for || entry.planned_for < data.today || entry.planned_for > last) continue
      into.dates.push({
        key: `package-${entry.key}`, at: entry.planned_for, title: entry.title,
        kind: `Werkstatt, ${some(entry.orders.length, 'Stück', 'Stücke')}`, to: { name: 'workshop-calendar' },
      })
    }
  }

  async function loadReadiness(into: FireState) {
    if (!moduleEnabled('readiness') || !auth.hasPerm('qualifications.view_qualification')) return
    const short = (await readinessApi.overview()).data.functions.filter((row) => row.available < row.needed)
    if (!short.length) return
    into.found.readiness = {
      key: 'readiness', module: 'Einsatzbereitschaft', value: short.length, tone: 'danger',
      label: short.length === 1 ? 'Funktion unter Bedarf' : 'Funktionen unter Bedarf',
      hint: short.slice(0, 3).map((row) => `${row.name} ${row.available} von ${row.needed}`).join(' · '),
      link: 'Einsatzbereitschaft', to: { name: 'qualifications', query: { tab: 'readiness' } },
    }
  }

  async function loadSubmissions(into: FireState) {
    if (!moduleEnabled('readiness') || !auth.hasPerm('qualifications.add_qualification')) return
    const { count } = (await readinessApi.submissions()).data
    if (!count) return
    into.found.submissions = {
      key: 'submissions', module: 'Nachweise', value: count, label: count === 1 ? 'Nachweis zu prüfen' : 'Nachweise zu prüfen',
      hint: 'von den Mitgliedern eingereicht', tone: 'warning', link: 'Prüfen', to: { name: 'evidence-submissions' },
    }
  }

  async function loadAccidents(into: FireState) {
    if (!moduleEnabled('accidents') || !auth.hasPerm('accidents.view_accidentreport')) return
    const { count } = (await accidentsApi.list({ open: 1, limit: 1 })).data
    if (!count) return
    into.found.accidents = {
      key: 'accidents', module: 'Unfallmeldungen', value: count, label: count === 1 ? 'offene Meldung' : 'offene Meldungen',
      tone: 'warning', link: 'Öffnen', to: { name: 'accidents' },
    }
  }

  async function loadBriefings(into: FireState) {
    if (!moduleEnabled('briefings') || !auth.hasPerm('operations.view_briefing')) return
    const due = (await operationsApi.dueBriefings()).data
    if (!due.length) return
    into.found.briefings = {
      key: 'briefings', module: 'Einweisungen', value: due.length, label: due.length === 1 ? 'Wiederholung fällig' : 'Wiederholungen fällig',
      tone: due.some((entry) => entry.overdue) ? 'danger' : 'warning',
      hint: due.slice(0, 2).map((entry) => `${entry.title} am ${formatDay(entry.repeat_on)}`).join(' · '),
      link: 'Einweisungen', to: { name: 'briefings' },
    }
  }

  async function loadAwards(into: FireState) {
    if (!moduleEnabled('awards') || !auth.hasPerm('members.view_event')) return
    const year = new Date().getFullYear()
    const due = (await awardsApi.proposals(year)).data.results.filter((entry) => entry.status === 'due')
    if (!due.length) return
    const honours = due.filter((entry) => entry.rule.kind === 'honour').length
    into.found.awards = {
      key: 'awards', module: 'Ehrungen & Beförderungen', value: due.length, label: `fällig in ${year}`, tone: 'neutral',
      hint: join([some(honours, 'Ehrung', 'Ehrungen'), some(due.length - honours, 'Beförderung', 'Beförderungen')], ', '),
      link: 'Ehrungen', to: { name: 'awards' },
    }
  }

  async function loadServices(into: FireState) {
    const brigade = moduleEnabled('operations') || moduleEnabled('equipment')
    if (!brigade || !auth.hasPerm('servicebook.view_service')) return
    const { data } = await servicebookApi.services.list({ start__gte: new Date().toISOString(), start__lte: `${until()}T23:59:59`, ordering: 'start', limit: MAX_DATES })
    for (const service of data.results) {
      into.dates.push({ key: `service-${service.id}`, at: service.start, title: service.topic || 'Dienst', kind: join(['Dienst', service.place ?? ''], ', '), to: `/servicebook/${service.id}` })
    }
  }

  async function load() {
    // Every run fills its own state: answers to an earlier one (another department) no longer reach the card.
    state.value = emptyState()
    const into = state.value
    await Promise.allSettled([
      loadOperations(), loadEquipment(into), loadPlannedChecks(into), loadReadiness(into), loadSubmissions(into), loadAccidents(into), loadBriefings(into), loadAwards(into), loadServices(into),
    ])
  }

  return { running, tiles, dates, afterUse, afterUseLink, load }
})
