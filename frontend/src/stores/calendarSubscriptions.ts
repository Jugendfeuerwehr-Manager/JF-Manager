/** Secret calendar addresses: of the own account (CAL-01, issue #57) and of a department. */
import { defineStore } from 'pinia'
import { ref } from 'vue'
import { calendarApi, departmentCalendarApi } from '@/api/duties'
import type { CalendarOverview, CreatedCalendarSubscription } from '@/types/duties'
import { getApiErrorMessage } from '@/utils/apiError'

interface AddressApi {
  overview(): Promise<{ data: CalendarOverview }>
  create(name: string): Promise<{ data: CreatedCalendarSubscription }>
  revoke(id: number): Promise<unknown>
}
interface AddressErrors { load: string, confirm: string, create: string, revoke: string }

function addressState(api: AddressApi, errors: AddressErrors) {
  const overview = ref<CalendarOverview | null>(null)
  const loading = ref(false)
  const saving = ref(false)
  const error = ref<string | null>(null)
  let latest = 0

  async function fetchOverview() {
    const request = ++latest
    loading.value = true
    error.value = null
    try {
      const { data } = await api.overview()
      if (request === latest) overview.value = data
    } catch (err) {
      if (request === latest) error.value = getApiErrorMessage(err, errors.load)
    } finally {
      if (request === latest) loading.value = false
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
      const { data } = await api.create(name)
      if (overview.value) {
        const { url: _secret, ...saved } = data
        overview.value = { ...overview.value, subscriptions: [...overview.value.subscriptions, saved] }
      }
      return data
    } catch (err) {
      const code = (err as { response?: { data?: { code?: string } } }).response?.data?.code
      error.value = code === 'reauthentication_required' ? errors.confirm : getApiErrorMessage(err, errors.create)
      return null
    } finally {
      saving.value = false
    }
  }

  async function revoke(id: number): Promise<boolean> {
    saving.value = true
    error.value = null
    try {
      await api.revoke(id)
      if (overview.value) overview.value = { ...overview.value, subscriptions: overview.value.subscriptions.filter(item => item.id !== id) }
      return true
    } catch (err) {
      error.value = getApiErrorMessage(err, errors.revoke)
      return false
    } finally {
      saving.value = false
    }
  }

  return { overview, loading, saving, error, fetchOverview, create, revoke }
}

export const useCalendarSubscriptionsStore = defineStore('calendarSubscriptions', () => addressState(calendarApi, {
  load: 'Deine Kalender-Abos konnten nicht geladen werden.',
  confirm: 'Bitte bestätige zuerst deine Anmeldung, um ein Kalender-Abo anzulegen.',
  create: 'Das Kalender-Abo konnte nicht angelegt werden.',
  revoke: 'Das Kalender-Abo konnte nicht widerrufen werden.',
}))

/** Always the addresses of one department, chosen with ``open``. */
export const useDepartmentCalendarStore = defineStore('departmentCalendar', () => {
  const department = ref(0)
  const state = addressState({
    overview: () => departmentCalendarApi.overview(department.value),
    create: name => departmentCalendarApi.create(department.value, name),
    revoke: id => departmentCalendarApi.revoke(department.value, id),
  }, {
    load: 'Die Kalender-Links der Abteilung konnten nicht geladen werden.',
    confirm: 'Bitte bestätige zuerst deine Anmeldung, um einen Kalender-Link anzulegen.',
    create: 'Der Kalender-Link konnte nicht angelegt werden.',
    revoke: 'Der Kalender-Link konnte nicht widerrufen werden.',
  })

  async function open(id: number) {
    department.value = id
    state.overview.value = null
    await state.fetchOverview()
  }

  return { ...state, department, open }
})
