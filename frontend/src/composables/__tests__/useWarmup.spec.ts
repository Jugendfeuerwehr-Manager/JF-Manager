import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { useWarmup } from '../useWarmup'

const m = vi.hoisted(() => {
  const asked: string[] = []
  const ask = (name: string) => vi.fn(async () => { asked.push(name) })
  return {
    asked,
    rights: new Set<string>(),
    departments: { activeDepartmentId: 1 as number | null },
    members: { prefetchMembers: ask('members'), preloadAllMembers: ask('all members') },
    training: { prefetchSessions: ask('training') },
    lists: { prefetchLists: ask('lists') },
    orders: { prefetchOrders: ask('orders') },
  }
})
vi.mock('@/utils/idle', () => ({ whenIdle: (task: () => void) => task(), savesData: () => false }))
vi.mock('@/stores/auth', () => ({ useAuthStore: () => ({ isAuthenticated: true, mfaSetupRequired: false, canAccessModule: (right: string) => m.rights.has(right) }) }))
vi.mock('@/stores/departments', () => ({ useDepartmentsStore: () => m.departments }))
vi.mock('@/stores/members', () => ({ useMembersStore: () => m.members }))
vi.mock('@/stores/parents', () => ({ useParentsStore: () => ({}) }))
vi.mock('@/stores/servicebook', () => ({ useServicebookStore: () => ({}) }))
vi.mock('@/stores/serviceRegistrations', () => ({ useServiceRegistrationsStore: () => ({}) }))
vi.mock('@/stores/training', () => ({ useTrainingStore: () => m.training }))
vi.mock('@/stores/lists', () => ({ useMemberListsStore: () => m.lists }))
vi.mock('@/stores/orders', () => ({ useOrdersStore: () => m.orders }))

describe('asking ahead after the start', () => {
  beforeEach(() => {
    m.asked.length = 0
    m.rights.clear()
    m.departments.activeDepartmentId = 1
  })

  it('takes the visible lists first and only modules the account may open', async () => {
    m.rights.add('view_order').add('view_member')
    useWarmup().warmupWhenIdle()
    await flushPromises()
    expect(m.asked).toEqual(['members', 'all members', 'orders'])
  })

  it('stops when another department is chosen', async () => {
    m.rights.add('view_order').add('view_member')
    m.members.preloadAllMembers.mockImplementationOnce(async () => { m.departments.activeDepartmentId = 2 })
    useWarmup().warmupWhenIdle()
    await flushPromises()
    expect(m.asked).toEqual(['members'])
  })
})
