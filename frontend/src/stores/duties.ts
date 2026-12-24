/** The services the signed-in staff account is asked for, and its own answers (issue #57). */
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { dutiesApi } from '@/api/duties'
import type { ReasonCategory } from '@/api/participation'
import type { Duty, DutyAnswer, DutyDetail } from '@/types/duties'
import { classifyApiError, getApiErrorMessage, type ApiErrorKind } from '@/utils/apiError'

export interface DutyAnswerResult { ok: boolean, code?: string, message?: string }

export const useDutiesStore = defineStore('duties', () => {
  const duties = ref<Duty[]>([])
  const loading = ref(false)
  const loaded = ref(false)
  const error = ref<string | null>(null)

  const current = ref<DutyDetail | null>(null)
  const currentLoading = ref(false)
  const currentError = ref<ApiErrorKind | null>(null)
  const saving = ref(false)

  const openCount = computed(() => duties.value.filter(duty => duty.state === 'open' && duty.may_answer).length)

  async function fetchDuties() {
    loading.value = true
    error.value = null
    try {
      duties.value = (await dutiesApi.list()).data.duties
      loaded.value = true
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Deine Dienste konnten nicht geladen werden.')
    } finally {
      loading.value = false
    }
  }

  let detailSeq = 0
  async function fetchDuty(id: number) {
    const seq = ++detailSeq
    if (current.value?.id !== id) current.value = null
    currentLoading.value = true
    currentError.value = null
    try {
      const { data } = await dutiesApi.detail(id)
      if (seq === detailSeq) adopt(data)
    } catch (err) {
      if (seq !== detailSeq) return
      current.value = null
      currentError.value = classifyApiError(err)
    } finally {
      if (seq === detailSeq) currentLoading.value = false
    }
  }

  function adopt(detail: DutyDetail) {
    current.value = detail
    duties.value = duties.value.map(duty => (duty.id === detail.id ? { ...duty, ...detail } : duty))
  }

  async function respond(
    duty: Duty, state: DutyAnswer, reason: { category?: ReasonCategory, note?: string } = {},
  ): Promise<DutyAnswerResult> {
    saving.value = true
    try {
      const { data } = await dutiesApi.respond(duty.id, {
        state, reason_category: reason.category ?? '', reason_note: reason.note ?? '', version: duty.version,
      })
      detailSeq++
      adopt(data)
      return { ok: true }
    } catch (err) {
      const response = (err as { response?: { status?: number, data?: { code?: string } } }).response
      // Answered on another device meanwhile: show that answer and let the person decide again.
      if (response?.status === 409) await fetchDuty(duty.id)
      return { ok: false, code: response?.data?.code, message: getApiErrorMessage(err, 'Deine Rückmeldung konnte nicht gespeichert werden.') }
    } finally {
      saving.value = false
    }
  }

  return { duties, loading, loaded, error, current, currentLoading, currentError, saving, openCount, fetchDuties, fetchDuty, respond }
})
