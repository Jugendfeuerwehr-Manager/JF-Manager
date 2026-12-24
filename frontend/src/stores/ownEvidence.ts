import { defineStore } from 'pinia'
import { ref } from 'vue'
import { readinessApi } from '@/api/readiness'
import type { OwnEvidence } from '@/types/readiness'
import { classifyApiError, getApiErrorMessage, type ApiErrorKind } from '@/utils/apiError'

/** „Meine Nachweise“, for staff accounts and the portal alike. */
export const useOwnEvidenceStore = defineStore('ownEvidence', () => {
  const data = ref<OwnEvidence | null>(null)
  const loading = ref(false)
  const loadError = ref<ApiErrorKind | null>(null)
  const sending = ref(false)
  const error = ref<string | null>(null)
  let portal = false

  async function fetchOwn(fromPortal = false) {
    portal = fromPortal
    loading.value = true
    loadError.value = null
    try {
      data.value = (await readinessApi.own(portal)).data
    } catch (err) {
      loadError.value = classifyApiError(err)
    } finally {
      loading.value = false
    }
  }

  async function handIn(type: number, acquired: string, file: File) {
    sending.value = true
    error.value = null
    const form = new FormData()
    form.append('type', String(type))
    form.append('date_acquired', acquired)
    form.append('file', file)
    try {
      data.value = (await readinessApi.handIn(form, portal)).data
      return true
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Der Nachweis konnte nicht gesendet werden.')
      return false
    } finally {
      sending.value = false
    }
  }

  return { data, loading, loadError, sending, error, fetchOwn, handIn }
})
