/**
 * Asks ahead for the first page of the lists opened most often (members, parents, servicebook),
 * so they appear at once even on the first visit.
 *
 * The answers only wait in the response cache; no store changes, so a late answer can never
 * replace a list that is already open with other filters. The parameters must match the first
 * request of the page, otherwise the page asks again. The active department is part of the key.
 */
import { watch } from 'vue'
import { useMembersStore } from '@/stores/members'
import { useParentsStore } from '@/stores/parents'
import { useServicebookStore } from '@/stores/servicebook'
import { useServiceRegistrationsStore } from '@/stores/serviceRegistrations'
import { useDepartmentsStore } from '@/stores/departments'
import { useAuthStore } from '@/stores/auth'
import { whenIdle } from '@/utils/idle'

let watcherStarted = false

export function useWarmup() {
  function warmup() {
    const auth = useAuthStore()
    if (!auth.isAuthenticated || auth.mfaSetupRequired) return

    if (auth.canAccessModule('view_member')) {
      useMembersStore().prefetchMembers({ offset: 0, limit: 20, ordering: 'lastname' })
    }
    if (auth.canAccessModule('view_parent')) {
      useParentsStore().prefetchParents({ offset: 0, limit: 20, ordering: 'lastname' })
    }
    if (!auth.canAccessModule('view_service')) return
    // Phones show the overview instead of the list (ServicesListView).
    if (window.innerWidth < 768) {
      useServiceRegistrationsStore().prefetchOverview({ department: useDepartmentsStore().activeDepartmentId })
    } else {
      useServicebookStore().prefetchServices({ offset: 0, limit: 12, ordering: 'start', end__gte: new Date().toISOString() })
    }
  }

  const warmupWhenIdle = () => whenIdle(warmup)

  /** Another department has other lists. Registers the watcher only once. */
  function watchDepartmentChanges() {
    if (watcherStarted) return
    watcherStarted = true
    watch(() => useDepartmentsStore().activeDepartmentId, warmupWhenIdle)
  }

  return { warmupWhenIdle, watchDepartmentChanges }
}
