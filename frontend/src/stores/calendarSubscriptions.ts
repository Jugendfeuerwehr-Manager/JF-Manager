/** Calendar subscriptions of the own account (CAL-01, issue #57). */
import { defineStore } from 'pinia'
import { ref } from 'vue'
import { calendarApi } from '@/api/duties'
import type { CalendarOverview, CreatedCalendarSubscription } from '@/types/duties'
import { getApiErrorMessage } from '@/utils/apiError'

export const useCalendarSubscriptionsStore = defineStore('calendarSubscriptions', () => {
  const overview = ref<CalendarOverview | null>(null)
  const loading = ref(false)
  const saving = ref(false)
  const error = ref<string | null>(null)

  async function fetchOverview() {
    loading.value = true
    error.value = null
    try {
      overview.value = (await calendarApi.overview()).data
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Deine Kalender-Abos konnten nicht geladen werden.')
    } finally {
      loading.value = false
    }
  }

  /**
   * Returns the new subscription with its address. The address is a secret and shown once, so it is
   * handed to the caller and never kept in the store.
   */
  async function create(name: string): Promise<CreatedCalendarSubscription | null> {
    saving.value = true
    error.value = null
    try {
      const { data } = await calendarApi.create(name)
      if (overview.value) {
        const { id, name: saved, created_at, last_used_at } = data
        overview.value = { ...overview.value, subscriptions: [...overview.value.subscriptions, { id, name: saved, created_at, last_used_at }] }
      }
      return data
    } catch (err) {
      const code = (err as { response?: { data?: { code?: string } } }).response?.data?.code
      error.value = code === 'reauthentication_required'
        ? 'Bitte bestätige zuerst deine Anmeldung, um ein Kalender-Abo anzulegen.'
        : getApiErrorMessage(err, 'Das Kalender-Abo konnte nicht angelegt werden.')
      return null
    } finally {
      saving.value = false
    }
  }

  async function revoke(id: number): Promise<boolean> {
    saving.value = true
    error.value = null
    try {
      await calendarApi.revoke(id)
      if (overview.value) overview.value = { ...overview.value, subscriptions: overview.value.subscriptions.filter(item => item.id !== id) }
      return true
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Das Kalender-Abo konnte nicht widerrufen werden.')
      return false
    } finally {
      saving.value = false
    }
  }

  return { overview, loading, saving, error, fetchOverview, create, revoke }
})
