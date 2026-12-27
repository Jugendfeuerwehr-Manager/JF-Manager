import { defineStore } from 'pinia'
import { ref } from 'vue'
import { operationsApi } from '@/api/operations'
import type { SeatPlan, SeatPlanInput, SeatPlanOptions } from '@/types/operations'
import { classifyApiError, getApiErrorMessage, type ApiErrorKind } from '@/utils/apiError'

export const useSeatPlansStore = defineStore('seatPlans', () => {
  const plans = ref<SeatPlan[]>([])
  const options = ref<SeatPlanOptions>({ presets: [], departments: [], organization: false, vehicles: [] })
  const loading = ref(false)
  const loadError = ref<ApiErrorKind | null>(null)
  const busy = ref(false)
  const error = ref<string | null>(null)

  async function read() {
    const [list, choice] = await Promise.all([operationsApi.seatPlans(), operationsApi.seatPlanOptions()])
    plans.value = list.data
    options.value = choice.data
  }

  async function fetchAll() {
    loading.value = true
    loadError.value = null
    try {
      await read()
    } catch (err) {
      loadError.value = classifyApiError(err)
    } finally {
      loading.value = false
    }
  }

  /** Every change also alters the seat counts of the vehicles, so both lists are read again. */
  async function change(request: () => Promise<unknown>, fallback: string) {
    busy.value = true
    error.value = null
    try {
      await request()
      await read()
      return true
    } catch (err) {
      error.value = getApiErrorMessage(err, fallback)
      return false
    } finally {
      busy.value = false
    }
  }

  const save = (plan: SeatPlanInput) => change(() => operationsApi.saveSeatPlan(plan), 'Der Sitzplan konnte nicht gespeichert werden.')
  const remove = (id: number) => change(() => operationsApi.removeSeatPlan(id), 'Der Sitzplan konnte nicht gelöscht werden.')
  const assign = (vehicle: number, plan: number | null) =>
    change(() => operationsApi.assignSeatPlan(vehicle, plan), 'Der Sitzplan konnte nicht zugeordnet werden.')

  return { plans, options, loading, loadError, busy, error, fetchAll, save, remove, assign }
})
