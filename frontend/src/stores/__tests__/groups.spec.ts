import { describe, it, expect, beforeEach, vi } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import type { AxiosResponse, InternalAxiosRequestConfig } from 'axios'
import { useGroupsStore } from '../groups'
import { groupsApi, membersApi } from '@/api/members'
import type { Member } from '@/types/members'

vi.mock('@/api/members')

function createMockAxiosResponse<T>(data: T): AxiosResponse<T> {
  return {
    data,
    status: 200,
    statusText: 'OK',
    headers: {},
    config: { headers: {} } as InternalAxiosRequestConfig,
  }
}

describe('Groups Store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    localStorage.clear()
  })

  describe('createGroup', () => {
    it('sends active department when selected', async () => {
      localStorage.setItem('activeDepartmentId', '7')
      const createdGroup = { id: 1, name: 'Alpha', department: 7 }
      vi.mocked(groupsApi.create).mockResolvedValue(createMockAxiosResponse(createdGroup))

      const store = useGroupsStore()
      await store.createGroup('Alpha')

      expect(groupsApi.create).toHaveBeenCalledWith({ name: 'Alpha', department: 7 })
      expect(store.groups).toEqual([createdGroup])
    })

    it('omits department when no active department is selected', async () => {
      const createdGroup = { id: 2, name: 'Beta', department: null }
      vi.mocked(groupsApi.create).mockResolvedValue(createMockAxiosResponse(createdGroup))

      const store = useGroupsStore()
      await store.createGroup('Beta')

      expect(groupsApi.create).toHaveBeenCalledWith({ name: 'Beta' })
      expect(store.groups).toEqual([createdGroup])
    })
  })

  describe('changeMemberGroups', () => {
    const alpha = { id: 1, name: 'Alpha', department: 7 }
    const beta = { id: 2, name: 'Beta', department: 7 }

    function storeWithMember() {
      const store = useGroupsStore()
      store.groups = [alpha, beta]
      store.members = [{ id: 5, name: 'Mia', lastname: 'Muster', groups: [alpha] } as unknown as Member]
      return store
    }

    it('adds a group and takes the server answer', async () => {
      vi.mocked(membersApi.changeGroups).mockResolvedValue(createMockAxiosResponse([alpha, beta]))
      const store = storeWithMember()

      await store.changeMemberGroups(5, { add: [2] })

      expect(membersApi.changeGroups).toHaveBeenCalledWith(5, { add: [2] })
      expect(store.members[0]!.groups.map((g) => g.id)).toEqual([1, 2])
    })

    it('moves with one request that adds and removes', async () => {
      vi.mocked(membersApi.changeGroups).mockResolvedValue(createMockAxiosResponse([beta]))
      const store = storeWithMember()

      await store.changeMemberGroups(5, { add: [2], remove: [1] })

      expect(membersApi.changeGroups).toHaveBeenCalledWith(5, { add: [2], remove: [1] })
      expect(store.members[0]!.groups).toEqual([beta])
    })

    it('rolls back the optimistic change when the server refuses', async () => {
      vi.mocked(membersApi.changeGroups).mockRejectedValue(new Error('single_group_only'))
      const store = storeWithMember()

      await expect(store.changeMemberGroups(5, { add: [2] })).rejects.toThrow('single_group_only')

      expect(store.members[0]!.groups).toEqual([alpha])
    })
  })
})
