import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { membersApi, type MemberListParams, statusesApi, groupsApi, eventsApi, eventTypesApi } from '@/api/members'
import type { Member, Status, Group, Event, EventCreate, EventType, MemberCreate } from '@/types/api'
import { getApiErrorMessage } from '@/utils/apiError'
import type { LeavePayload } from '@/types/membership'

export const useMembersStore = defineStore('members', () => {
  // State
  const members = ref<Member[]>([])
  const currentMember = ref<Member | null>(null)
  const statuses = ref<Status[]>([])
  const groups = ref<Group[]>([])
  const events = ref<Event[]>([])
  const eventTypes = ref<EventType[]>([])
  const loading = ref(false)
  const error = ref<string | null>(null)
  const pagination = ref({
    count: 0,
    next: null as string | null,
    previous: null as string | null
  })

  // Computed
  const memberOptions = computed(() => 
    members.value.map(m => ({ 
      label: m.full_name, 
      value: m.id 
    }))
  )

  const statusOptions = computed(() => 
    statuses.value.map(s => ({ 
      label: s.name, 
      value: s.id,
      color: s.color
    }))
  )

  const groupOptions = computed(() => 
    groups.value.map(g => ({ 
      label: g.name, 
      value: g.id 
    }))
  )

  // Actions
  let latestFetch = 0

  async function fetchMembers(params?: MemberListParams) {
    const fetchId = ++latestFetch
    loading.value = true
    error.value = null
    try {
      const response = await membersApi.list(params)
      // A slow answer to an earlier filter must not replace the current one.
      if (fetchId !== latestFetch) return
      members.value = response.data.results
      pagination.value = {
        count: response.data.count,
        next: response.data.next,
        previous: response.data.previous
      }
    } catch (err) {
      if (fetchId !== latestFetch) return
      error.value = getApiErrorMessage(err, 'Mitglieder konnten nicht geladen werden')
      throw err
    } finally {
      if (fetchId === latestFetch) loading.value = false
    }
  }

  async function fetchMemberById(id: number) {
    loading.value = true
    error.value = null

    try {
      const response = await membersApi.get(id)
      currentMember.value = response.data
      return response.data
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Failed to fetch member')
      throw err
    } finally {
      loading.value = false
    }
  }

  async function createMember(data: MemberCreate | FormData) {
    loading.value = true
    error.value = null

    try {
      const response = await membersApi.create(data)
      members.value.unshift(response.data)
      return response.data
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Failed to create member')
      throw err
    } finally {
      loading.value = false
    }
  }

  async function updateMember(id: number, data: Partial<MemberCreate> | FormData) {
    loading.value = true
    error.value = null

    try {
      const response = await membersApi.update(id, data)
      const index = members.value.findIndex((m) => m.id === id)
      if (index !== -1) {
        members.value[index] = response.data
      }
      if (currentMember.value?.id === id) {
        currentMember.value = response.data
      }
      return response.data
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Failed to update member')
      throw err
    } finally {
      loading.value = false
    }
  }

  async function deleteMember(id: number) {
    loading.value = true
    error.value = null

    try {
      await membersApi.delete(id)
      members.value = members.value.filter((m) => m.id !== id)
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Failed to delete member')
      throw err
    } finally {
      loading.value = false
    }
  }

  // Health notes are fetched only on explicit request (step-up) and kept per member.
  const healthNotes = ref<Record<number, string>>({})
  const healthLoading = ref(false)
  const healthError = ref<string | null>(null)

  async function fetchHealthNotes(id: number) {
    healthLoading.value = true
    healthError.value = null
    try {
      healthNotes.value = { ...healthNotes.value, [id]: (await membersApi.health(id)).data.health_notes }
      return true
    } catch (err) {
      healthError.value = getApiErrorMessage(err, 'Gesundheitsangaben konnten nicht geladen werden')
      return false
    } finally {
      healthLoading.value = false
    }
  }

  async function saveHealthNotes(id: number, text: string) {
    healthLoading.value = true
    healthError.value = null
    try {
      healthNotes.value = { ...healthNotes.value, [id]: (await membersApi.saveHealth(id, text)).data.health_notes }
      return true
    } catch (err) {
      healthError.value = getApiErrorMessage(err, 'Gesundheitsangaben konnten nicht gespeichert werden')
      return false
    } finally {
      healthLoading.value = false
    }
  }

  function forgetHealthNotes(id: number) {
    const { [id]: _removed, ...rest } = healthNotes.value
    healthNotes.value = rest
  }

  /** Record or withdraw a leave; the leave date starts the anonymization deadline. */
  async function recordLeave(id: number, data: LeavePayload) {
    loading.value = true
    error.value = null
    try {
      const response = await membersApi.leave(id, data)
      if (currentMember.value?.id === id) currentMember.value = response.data
      const index = members.value.findIndex((m) => m.id === id)
      if (index !== -1) members.value[index] = response.data
      return response.data
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Austritt konnte nicht gespeichert werden')
      throw err
    } finally {
      loading.value = false
    }
  }

  /** DSGVO: replace identifying data; the row stays for statistics. */
  async function anonymizeMember(id: number) {
    loading.value = true
    error.value = null
    try {
      const response = await membersApi.anonymize(id)
      if (currentMember.value?.id === id) currentMember.value = response.data
      members.value = members.value.filter((m) => m.id !== id)
      return response.data
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Anonymisieren fehlgeschlagen')
      throw err
    } finally {
      loading.value = false
    }
  }

  async function fetchStatuses() {
    try {
      const response = await statusesApi.list()
      statuses.value = response.data.results || []
    } catch (err) {
      console.error('Failed to fetch statuses:', err)
      statuses.value = []
    }
  }

  async function fetchGroups() {
    try {
      const response = await groupsApi.list()
      groups.value = response.data.results || []
    } catch (err) {
      console.error('Failed to fetch groups:', err)
      groups.value = []
    }
  }

  async function fetchEvents(params?: { member?: number; type?: number; ordering?: string }) {
    try {
      const response = await eventsApi.list(params)
      events.value = response.data.results || []
    } catch (err) {
      console.error('Failed to fetch events:', err)
      events.value = []
    }
  }

  async function fetchEventTypes() {
    try {
      const response = await eventTypesApi.list()
      eventTypes.value = response.data.results || []
    } catch (err) {
      console.error('Failed to fetch event types:', err)
      eventTypes.value = []
    }
  }

  async function createEvent(data: EventCreate) {
    loading.value = true
    error.value = null

    try {
      const response = await eventsApi.create(data)
      events.value.unshift(response.data)
      return response.data
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Failed to create event')
      throw err
    } finally {
      loading.value = false
    }
  }

  async function exportExcel(columns?: string[], filters?: MemberListParams) {
    loading.value = true
    error.value = null

    try {
      const response = await membersApi.exportExcel(columns, filters)
      
      // Create a download link and trigger download
      const url = window.URL.createObjectURL(new Blob([response.data]))
      const link = document.createElement('a')
      link.href = url
      
      // Generate filename with current date
      const date = new Date().toISOString().split('T')[0]
      link.setAttribute('download', `mitglieder_${date}.xlsx`)
      
      document.body.appendChild(link)
      link.click()
      
      // Cleanup
      link.remove()
      window.URL.revokeObjectURL(url)
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Failed to export members')
      throw err
    } finally {
      loading.value = false
    }
  }

  return {
    // State
    members,
    currentMember,
    statuses,
    groups,
    events,
    eventTypes,
    loading,
    error,
    pagination,
    // Computed
    memberOptions,
    statusOptions,
    groupOptions,
    // Actions
    fetchMembers,
    fetchMemberById,
    createMember,
    updateMember,
    deleteMember,
    anonymizeMember,
    recordLeave,
    healthNotes,
    healthLoading,
    healthError,
    fetchHealthNotes,
    saveHealthNotes,
    forgetHealthNotes,
    fetchStatuses,
    fetchGroups,
    fetchEvents,
    fetchEventTypes,
    createEvent,
    exportExcel,
    resetStore: () => {
      members.value = []
      currentMember.value = null
      statuses.value = []
      groups.value = []
      events.value = []
      eventTypes.value = []
      error.value = null
      pagination.value = {
        count: 0,
        next: null,
        previous: null
      }
    }
  }
})
