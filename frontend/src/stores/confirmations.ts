import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { operationsApi } from '@/api/operations'
import type { ConfirmationOptions, ConfirmationRequest } from '@/types/operations'
import { classifyApiError, getApiErrorMessage, readBlobError, type ApiErrorKind } from '@/utils/apiError'
import { downloadBlob } from '@/utils/downloadBlob'

/** Confirmations for employers: who took part in an operation from when to when. */
export const useConfirmationsStore = defineStore('confirmations', () => {
  const options = ref<ConfirmationOptions | null>(null)
  const loading = ref(false)
  const loadError = ref<ApiErrorKind | null>(null)
  const sending = ref(false)
  const downloading = ref(false)
  const error = ref<string | null>(null)
  /** The worker is still busy; the dialog asks again until it is done. */
  const running = computed(() => options.value?.people.some((person) => person.last?.status === 'pending' || person.last?.status === 'sending') ?? false)

  async function open(operation: number) {
    options.value = null
    error.value = null
    loadError.value = null
    loading.value = true
    try {
      options.value = (await operationsApi.confirmations(operation)).data
    } catch (err) {
      loadError.value = classifyApiError(err)
    } finally {
      loading.value = false
    }
  }

  /** Only the state of the sending; a failed look is repeated by the next one. */
  async function refresh(operation: number) {
    try {
      options.value = (await operationsApi.confirmations(operation)).data
    } catch { /* next round */ }
  }

  async function send(operation: number, data: ConfirmationRequest) {
    sending.value = true
    error.value = null
    try {
      options.value = (await operationsApi.sendConfirmations(operation, data)).data
      return true
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Die Bestätigungen konnten nicht gesendet werden.')
      return false
    } finally {
      sending.value = false
    }
  }

  async function download(operation: number, data: ConfirmationRequest, filename: string) {
    downloading.value = true
    error.value = null
    try {
      downloadBlob((await operationsApi.confirmationFile(operation, data)).data, filename)
      return true
    } catch (err) {
      error.value = getApiErrorMessage(await readBlobError(err), 'Die Word-Datei konnte nicht erstellt werden.')
      return false
    } finally {
      downloading.value = false
    }
  }

  return { options, loading, loadError, sending, downloading, error, running, open, refresh, send, download }
})
