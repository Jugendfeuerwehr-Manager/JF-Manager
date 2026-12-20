/**
 * Pinia store for member groups
 */

import { defineStore } from 'pinia'
import { ref } from 'vue'
import { groupsApi, membersApi } from '@/api/members'
import { getApiErrorMessage } from '@/utils/apiError'
import type { Group, Member } from '@/types/members'

export type { Group }

export const useGroupsStore = defineStore('groups', () => {
  // State
  const groups = ref<Group[]>([])
  const members = ref<Member[]>([])
  const loading = ref(false)
  const saving = ref(false)
  const error = ref<string | null>(null)

  // Actions
  async function fetchGroups() {
    loading.value = true
    error.value = null
    try {
      const response = await groupsApi.list()
      groups.value = response.data.results
      return groups.value
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Fehler beim Laden der Gruppen')
      throw err
    } finally {
      loading.value = false
    }
  }

  async function fetchAllMembers() {
    const response = await membersApi.list({ limit: 1000, ordering: 'lastname,name' })
    members.value = response.data.results
    return members.value
  }

  async function createGroup(name: string): Promise<Group> {
    saving.value = true
    try {
      const activeDepartmentRaw = localStorage.getItem('activeDepartmentId')
      const activeDepartmentId = activeDepartmentRaw ? Number(activeDepartmentRaw) : null
      const payload: Omit<Group, 'id'> = {
        name,
        ...(Number.isInteger(activeDepartmentId) && activeDepartmentId !== null
          ? { department: activeDepartmentId }
          : {}),
      }

      const response = await groupsApi.create(payload)
      groups.value = [...groups.value, response.data].sort((a, b) => a.name.localeCompare(b.name))
      return response.data
    } finally {
      saving.value = false
    }
  }

  async function updateGroup(id: number, name: string): Promise<Group> {
    saving.value = true
    try {
      const response = await groupsApi.update(id, { name })
      const idx = groups.value.findIndex((g) => g.id === id)
      if (idx !== -1) groups.value[idx] = response.data
      return response.data
    } finally {
      saving.value = false
    }
  }

  async function deleteGroup(id: number): Promise<void> {
    await groupsApi.delete(id)
    groups.value = groups.value.filter((g) => g.id !== id)
    // Drop the deleted group from every member that had it
    members.value.forEach((m) => {
      m.groups = m.groups.filter((g) => g.id !== id)
    })
  }

  /** Adds and removes groups of one member; optimistic, rolled back when the server refuses. */
  async function changeMemberGroups(memberId: number, change: { add?: number[], remove?: number[] }): Promise<void> {
    const member = members.value.find((m) => m.id === memberId)
    const previous = member ? [...member.groups] : []
    if (member) {
      const remove = new Set(change.remove ?? [])
      const kept = member.groups.filter((g) => !remove.has(g.id))
      const added = groups.value.filter((g) => change.add?.includes(g.id) && !kept.some((k) => k.id === g.id))
      member.groups = [...kept, ...added]
    }
    try {
      const response = await membersApi.changeGroups(memberId, change)
      if (member) member.groups = response.data
    } catch (err) {
      if (member) member.groups = previous
      throw err
    }
  }

  /** Board move: leave ``fromGroupId`` (if any) and join ``toGroupId`` (if any) in one request. */
  function moveMember(memberId: number, fromGroupId: number | null, toGroupId: number | null): Promise<void> {
    return changeMemberGroups(memberId, {
      add: toGroupId === null ? [] : [toGroupId],
      remove: fromGroupId === null ? [] : [fromGroupId],
    })
  }

  return {
    groups,
    members,
    loading,
    saving,
    error,
    fetchGroups,
    fetchAllMembers,
    createGroup,
    updateGroup,
    deleteGroup,
    changeMemberGroups,
    moveMember,
  }
})
