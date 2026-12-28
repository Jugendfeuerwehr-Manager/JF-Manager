/** Answers of the staff for one service, as planners see and record them (issue #57). */
import { defineStore } from 'pinia'
import { ref } from 'vue'
import { staffResponsesApi } from '@/api/duties'
import type { ReasonCategory, ResponseRequestResult } from '@/api/participation'
import type { DutyAnswer, StaffResponsePerson, StaffResponses } from '@/types/duties'
import { getApiErrorMessage } from '@/utils/apiError'

export const useStaffResponsesStore = defineStore('staffResponses', () => {
  const sessionId = ref<number | null>(null)
  const data = ref<StaffResponses | null>(null)
  const loading = ref(false)
  const error = ref<string | null>(null)
  const busyUser = ref<number | null>(null)
  const asking = ref(false)

  async function load(id: number) {
    if (sessionId.value !== id) data.value = null
    sessionId.value = id
    loading.value = true
    error.value = null
    try {
      const response = await staffResponsesApi.list(id)
      if (sessionId.value === id) data.value = response.data
    } catch (err) {
      if (sessionId.value === id) error.value = getApiErrorMessage(err, 'Die Rückmeldungen der Betreuenden konnten nicht geladen werden.')
    } finally {
      loading.value = false
    }
  }

  /** Records an answer given by phone or in person; returns an error message or null. */
  async function record(
    person: StaffResponsePerson, state: DutyAnswer, reason: { category?: ReasonCategory, note?: string } = {},
  ): Promise<string | null> {
    const id = sessionId.value
    if (id === null) return null
    busyUser.value = person.user_id
    try {
      const response = await staffResponsesApi.record(id, person.user_id, {
        state, reason_category: reason.category ?? '', reason_note: reason.note ?? '', version: person.version,
      })
      if (sessionId.value === id) data.value = response.data
      return null
    } catch (err) {
      const status = (err as { response?: { status?: number } }).response?.status
      if (status === 409) await load(id)
      return getApiErrorMessage(err, 'Die Rückmeldung konnte nicht erfasst werden.')
    } finally {
      busyUser.value = null
    }
  }

  async function ask(): Promise<{ result?: ResponseRequestResult, message?: string }> {
    if (sessionId.value === null) return {}
    asking.value = true
    try {
      const result = (await staffResponsesApi.ask(sessionId.value)).data
      if (data.value) data.value = { ...data.value, requested_at: result.response_requested_at }
      return { result }
    } catch (err) {
      return { message: getApiErrorMessage(err, 'Die Bitte um Rückmeldung konnte nicht versendet werden.') }
    } finally {
      asking.value = false
    }
  }

  return { sessionId, data, loading, error, busyUser, asking, load, record, ask }
})
