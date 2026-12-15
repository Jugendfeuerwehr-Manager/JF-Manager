import { defineStore } from 'pinia'
import { ref } from 'vue'
import { portalApi } from '@/api/portal'
import type { PortalFeedbackEntry } from '@/types/events'
import { getApiErrorMessage } from '@/utils/apiError'

/** Feedback for parents in the portal (issue #58): entries the team made visible for one person. */
export const usePortalFeedbackStore = defineStore('portalFeedback', () => {
  const entries = ref<PortalFeedbackEntry[]>([])
  const personId = ref<number | null>(null)
  const loading = ref(false)
  const error = ref<string | null>(null)

  async function load(member: number) {
    loading.value = true
    error.value = null
    // Never show another person's entries while the new ones load.
    if (personId.value !== member) entries.value = []
    personId.value = member
    try {
      const response = await portalApi.feedback(member)
      if (personId.value === member) entries.value = response.data.results
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Rückmeldungen konnten nicht geladen werden')
    } finally {
      loading.value = false
    }
  }

  function clear() {
    entries.value = []
    personId.value = null
    error.value = null
  }

  return { entries, personId, loading, error, load, clear }
})
