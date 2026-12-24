import { defineStore } from 'pinia'
import { ref } from 'vue'
import { equipmentApi } from '@/api/equipment'
import { servicebookApi } from '@/api/servicebook'
import type { AssetRef, CylinderFill, VehicleRow, WorkOrder, WorkPackage } from '@/types/equipment'
import type { Service } from '@/types/servicebook'
import { classifyApiError, getApiErrorMessage, type ApiErrorKind } from '@/utils/apiError'

/** Work packages of one or all workshops, replacements, recalls and cylinder fills. */
export const useWorkPackagesStore = defineStore('workPackages', () => {
  const packages = ref<WorkPackage[]>([])
  const swapBacks = ref<WorkOrder[]>([])
  const vehicles = ref<VehicleRow[]>([])
  const services = ref<Service[]>([])
  const today = ref('')
  const loading = ref(false)
  const loadError = ref<ApiErrorKind | null>(null)
  const busy = ref(false)
  const error = ref<string | null>(null)
  let workshop: number | undefined

  async function refresh() {
    const { data } = await equipmentApi.packages(workshop)
    packages.value = data.packages
    today.value = data.today
  }

  async function open(id?: number) {
    workshop = id
    loading.value = true
    loadError.value = null
    try {
      await refresh()
    } catch (err) {
      loadError.value = classifyApiError(err)
    } finally {
      loading.value = false
    }
  }

  async function run<T>(request: () => Promise<T>, fallback: string): Promise<T | null> {
    busy.value = true
    error.value = null
    try {
      return await request()
    } catch (err) {
      error.value = getApiErrorMessage(err, fallback)
      return null
    } finally {
      busy.value = false
    }
  }

  const plan = (orders: number[], day: string | null) =>
    run(async () => {
      await equipmentApi.planOrders(orders, day)
      await refresh()
      return true
    }, 'Der Termin wurde nicht gespeichert.')

  const move = (orders: number[], station: number) =>
    run(async () => {
      await equipmentApi.moveOrders(orders, station)
      await refresh()
      return true
    }, 'Die Stücke wurden nicht verschoben.')

  const candidates = (order: number) =>
    run(async () => (await equipmentApi.replacementCandidates(order)).data, 'Ersatzstücke konnten nicht geladen werden.')

  const setReplacement = (order: number, asset: number) =>
    run(async () => {
      await equipmentApi.setReplacement(order, asset)
      await refresh()
      return true
    }, 'Der Ersatz wurde nicht eingetragen.')

  const swapBack = (order: number) =>
    run(async () => {
      await equipmentApi.swapBack(order)
      await fetchLoadState()
      return true
    }, 'Der Rücktausch wurde nicht gespeichert.')

  /** What is missing on the vehicles and which originals can go back. */
  async function fetchLoadState() {
    const [rows, waiting] = await Promise.all([equipmentApi.vehicles(), equipmentApi.swapBacks()])
    vehicles.value = rows.data
    swapBacks.value = waiting.data
  }

  /** Training dates as grey background of the calendar; without them the calendar still works. */
  async function fetchServices(from: string, to: string) {
    try {
      services.value = (await servicebookApi.services.list({ start__gte: from, start__lte: `${to}T23:59:59`, limit: 100 })).data.results
    } catch {
      services.value = []
    }
  }

  const recall = (assets: number[], title: string): Promise<{ blocked: number; without_workshop: AssetRef[] } | null> =>
    run(async () => (await equipmentApi.recall(assets, title)).data, 'Der Rückruf wurde nicht angelegt.')

  const fills = (asset: number): Promise<CylinderFill[] | null> =>
    run(async () => (await equipmentApi.fills(asset)).data.results, 'Das Füllprotokoll konnte nicht geladen werden.')

  const addFills = (data: { assets: number[]; pressure: number; visual_ok: boolean; notes?: string }) =>
    run(async () => (await equipmentApi.addFills(data)).data, 'Die Füllung wurde nicht gespeichert.')

  return {
    packages, swapBacks, vehicles, services, today, loading, loadError, busy, error,
    open, plan, move, candidates, setReplacement, swapBack, fetchLoadState, fetchServices, recall, fills, addFills,
  }
})
