import { defineStore } from 'pinia'
import { ref } from 'vue'
import { memberViewsApi } from '@/api/memberViews'
import type { MemberViewData, SavedMemberView, SavedMemberViewChanges } from '@/types/memberTable'
import { getApiErrorMessage } from '@/utils/apiError'
import { cachedLoader } from '@/utils/responseCache'

/** Own and shared named views of the member table for the active department. */
export const useMemberViewsStore = defineStore('memberViews', () => {
  const views = ref<SavedMemberView[]>([])
  const saving = ref(false)
  const error = ref<string | null>(null)

  /** The table works without saved views, so a failed load only leaves the menu shorter. */
  const loadViews = cachedLoader({
    name: 'memberViews',
    request: (department: number | null) => memberViewsApi.list(department),
    apply: (data) => { views.value = data.results },
  })

  async function fetchViews(department: number | null) {
    try {
      await loadViews(department)
    } catch {
      views.value = []
    }
  }

  async function run<T>(action: () => Promise<T>, fallback: string): Promise<T | null> {
    saving.value = true
    error.value = null
    try {
      return await action()
    } catch (e) {
      error.value = getApiErrorMessage(e, fallback)
      return null
    } finally {
      saving.value = false
    }
  }

  function sorted(list: SavedMemberView[]) {
    return [...list].sort((a, b) => a.name.localeCompare(b.name, 'de'))
  }

  async function create(department: number | null, name: string, data: MemberViewData, shared: boolean) {
    return run(async () => {
      const saved = (await memberViewsApi.create(department, name, data, shared)).data
      views.value = sorted([...views.value, saved])
      return saved
    }, 'Ansicht konnte nicht gespeichert werden')
  }

  async function update(id: number, changes: SavedMemberViewChanges) {
    return run(async () => {
      const saved = (await memberViewsApi.update(id, changes)).data
      views.value = sorted(views.value.map((view) => (view.id === id ? saved : view)))
      return saved
    }, 'Ansicht konnte nicht gespeichert werden')
  }

  async function remove(id: number) {
    return run(async () => {
      await memberViewsApi.remove(id)
      views.value = views.value.filter((view) => view.id !== id)
      return true
    }, 'Ansicht konnte nicht gelöscht werden')
  }

  function clearError() {
    error.value = null
  }

  return { views, saving, error, fetchViews, create, update, remove, clearError }
})
