/**
 * Asks ahead for the first page of the lists opened most often (members, parents, servicebook),
 * so they appear at once even on the first visit.
 *
 * All members of the department, the exercises of the month, lists and orders follow.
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
import { useTrainingStore } from '@/stores/training'
import { useMemberListsStore } from '@/stores/lists'
import { useOrdersStore } from '@/stores/orders'
import { calendarRequest } from '@/components/training/utils/calendarRequest'
import { savesData, whenIdle } from '@/utils/idle'

let watcherStarted = false

export function useWarmup() {
  function warmup() {
    const auth = useAuthStore()
    if (!auth.isAuthenticated || auth.mfaSetupRequired) return

    if (auth.canAccessModule('view_member')) {
      void useMembersStore().prefetchMembers({ offset: 0, limit: 20, ordering: 'lastname' })
    }
    if (auth.canAccessModule('view_parent')) {
      void useParentsStore().prefetchParents({ offset: 0, limit: 20, ordering: 'lastname' })
    }
    if (auth.canAccessModule('view_service')) {
      // Phones show the overview instead of the list (ServicesListView).
      if (window.innerWidth < 768) {
        void useServiceRegistrationsStore().prefetchOverview({ department: useDepartmentsStore().activeDepartmentId })
      } else {
        void useServicebookStore().prefetchServices({ offset: 0, limit: 12, ordering: 'start', end__gte: new Date().toISOString() })
      }
    }
    whenIdle(() => void warmupRest())
  }

  /** The larger or less often opened lists, one after the other, so nobody waits because of them. */
  async function warmupRest() {
    if (savesData()) return
    const auth = useAuthStore()
    const { activeDepartmentId } = useDepartmentsStore()
    const now = new Date()
    const steps: [string, () => Promise<void>][] = [
      ['view_member', () => useMembersStore().preloadAllMembers()],
      ['view_trainingsession', () => useTrainingStore().prefetchSessions(calendarRequest(now.getFullYear(), now.getMonth()))],
      ['view_memberlist', () => useMemberListsStore().prefetchLists()],
      ['view_order', () => useOrdersStore().prefetchOrders({})],
    ]
    for (const [permission, step] of steps) {
      // Another department was chosen meanwhile; its own round is already on the way.
      if (useDepartmentsStore().activeDepartmentId !== activeDepartmentId) return
      if (auth.canAccessModule(permission)) await step()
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
