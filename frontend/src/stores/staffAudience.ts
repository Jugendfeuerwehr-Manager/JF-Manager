/** Defaults for participation and reminders, and the staff circles of the departments (issue #57). */
import { defineStore } from 'pinia'
import { ref } from 'vue'
import { staffAudienceApi } from '@/api/staffAudience'
import type {
  AudienceChoices, AudienceSelection, DefaultsOverview, DefaultsTarget, ParticipationDefaultValues, StaffCircle, StaffCircleInput,
} from '@/types/staffAudience'
import { classifyApiError, getApiErrorMessage } from '@/utils/apiError'

export const useStaffAudienceStore = defineStore('staffAudience', () => {
  const defaults = ref<DefaultsOverview | null>(null)
  const defaultsLoading = ref(false)
  const defaultsError = ref<string | null>(null)
  /** The account plans no department: the cards are not shown at all. */
  const forbidden = ref(false)

  const choices = ref<Record<number, AudienceChoices>>({})
  const choicesLoading = ref(false)
  const choicesError = ref<string | null>(null)
  const saving = ref(false)
  const saveError = ref<string | null>(null)

  async function fetchDefaults() {
    defaultsLoading.value = true
    defaultsError.value = null
    try {
      defaults.value = (await staffAudienceApi.defaults()).data
      forbidden.value = false
    } catch (err) {
      forbidden.value = classifyApiError(err) === 'forbidden'
      defaultsError.value = getApiErrorMessage(err, 'Die Standards konnten nicht geladen werden.')
    } finally {
      defaultsLoading.value = false
    }
  }

  async function saveDefaults(target: DefaultsTarget, values: ParticipationDefaultValues | null): Promise<boolean> {
    const overview = defaults.value
    const row = target === 'org' ? overview?.organization : overview?.departments.find(item => item.id === target)
    if (!row) return false
    saving.value = true
    saveError.value = null
    try {
      defaults.value = (await staffAudienceApi.saveDefaults(target, values, row.version)).data
      return true
    } catch (err) {
      saveError.value = defaultsMessage(err)
      return false
    } finally {
      saving.value = false
    }
  }

  async function fetchChoices(department: number, force = false) {
    if (choices.value[department] && !force) return
    choicesLoading.value = true
    choicesError.value = null
    try {
      const { data } = await staffAudienceApi.choices(department)
      choices.value = { ...choices.value, [department]: data }
    } catch (err) {
      choicesError.value = getApiErrorMessage(err, 'Die Personenkreise konnten nicht geladen werden.')
    } finally {
      choicesLoading.value = false
    }
  }

  async function saveCircle(
    department: number, body: StaffCircleInput, circle: StaffCircle | null = null, archived = false,
  ): Promise<boolean> {
    saving.value = true
    saveError.value = null
    try {
      if (circle) await staffAudienceApi.updateCircle(circle.id, { ...body, archived, version: circle.version })
      else await staffAudienceApi.createCircle(department, body)
      // Another circle may have lost the "Standard" mark, so the whole list is read again.
      await fetchChoices(department, true)
      return true
    } catch (err) {
      saveError.value = getApiErrorMessage(err, 'Der Personenkreis konnte nicht gespeichert werden.')
      return false
    } finally {
      saving.value = false
    }
  }

  /** Names of everybody a selection reaches; without a selection the default circle counts. */
  function reachedPeople(department: number, selection: AudienceSelection): string[] {
    const known = choices.value[department]
    if (!known) return []
    const ids = new Set(selection.users)
    known.circles.filter(circle => selection.circles.includes(circle.id)).forEach(circle => circle.member_ids.forEach(id => ids.add(id)))
    if (!selection.circles.length && !selection.users.length) known.default_member_ids.forEach(id => ids.add(id))
    return known.people.filter(person => ids.has(person.id)).map(person => person.name)
  }

  return {
    defaults, defaultsLoading, defaultsError, forbidden, choices, choicesLoading, choicesError, saving, saveError,
    fetchDefaults, saveDefaults, fetchChoices, saveCircle, reachedPeople,
  }
})

/** Errors of the values arrive nested (`{values: {reminders_open: [...]}}`). */
function defaultsMessage(err: unknown): string {
  const values = (err as { response?: { data?: { values?: unknown } } }).response?.data?.values
  const first = values && typeof values === 'object' ? Object.values(values)[0] : values
  const message = Array.isArray(first) ? first[0] : first
  if (typeof message === 'string') return message
  return getApiErrorMessage(err, 'Die Standards konnten nicht gespeichert werden.')
}
