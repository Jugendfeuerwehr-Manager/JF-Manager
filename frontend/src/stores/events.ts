import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { eventsApi, eventTypesApi } from '@/api/members'
import type { Event, EventType, EventCreate } from '@/types/api'
import type { EventTypeCreate } from '@/types/events'
import { getApiErrorMessage } from '@/utils/apiError'

export const useEventsStore = defineStore('events', () => {
  // State
  const events = ref<Event[]>([])
  const eventTypes = ref<EventType[]>([])
  const eventTypesDepartmentContext = ref<number | null | undefined>(undefined)
  const loading = ref(false)
  const error = ref<string | null>(null)
  /** Entries of one service (attendance view, issue #58). */
  const serviceEvents = ref<Event[]>([])
  /** Revealed texts of entries shown to parents; forgotten when the view closes. */
  const revealedTexts = ref<Record<number, string>>({})
  const revealing = ref<number | null>(null)

  // Getters
  const eventTypeOptions = computed(() =>
    eventTypes.value.map(t => ({
      label: t.department === null ? `${t.name} (Global)` : t.name,
      value: t.id
    }))
  )

  const getEventsByMember = computed(() => {
    return (memberId: number) => {
      return events.value
        .filter(e => e.member === memberId)
        .sort((a, b) => new Date(b.datetime).getTime() - new Date(a.datetime).getTime())
    }
  })

  const eventCount = computed(() => events.value.length)

  // Actions
  async function fetchEventTypes() {
    const activeDepartmentRaw = localStorage.getItem('activeDepartmentId')
    const activeDepartmentId = activeDepartmentRaw ? Number(activeDepartmentRaw) : null

    if (eventTypes.value.length > 0 && eventTypesDepartmentContext.value === activeDepartmentId) {
      return eventTypes.value
    }

    try {
      const response = await eventTypesApi.list()
      eventTypes.value = response.data.results || []
      eventTypesDepartmentContext.value = activeDepartmentId
      return eventTypes.value
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Fehler beim Laden der Ereignistypen')
      throw err
    }
  }

  function invalidateEventTypesCache() {
    eventTypesDepartmentContext.value = undefined
  }

  async function fetchEventsForMember(memberId: number) {
    loading.value = true
    error.value = null
    try {
      const response = await eventsApi.list({ 
        member: memberId, 
        ordering: '-datetime' 
      })
      const memberEvents = response.data.results || []
      
      // Update events array - replace existing member events
      events.value = [
        ...events.value.filter(e => e.member !== memberId),
        ...memberEvents
      ]
      
      return memberEvents
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Fehler beim Laden der Einträge')
      throw err
    } finally {
      loading.value = false
    }
  }

  async function createEvent(eventData: EventCreate) {
    loading.value = true
    error.value = null
    try {
      // Prepare data in the format expected by the API
      const apiData: EventCreate = {
        member: eventData.member,
        type: eventData.type,
        datetime: eventData.datetime,
        notes: eventData.notes || '',
        ...(eventData.service !== undefined && { service: eventData.service }),
        ...(eventData.parent_visible !== undefined && { parent_visible: eventData.parent_visible })
      }
      const response = await eventsApi.create(apiData)
      events.value.unshift(response.data)
      if (response.data.service) serviceEvents.value.unshift(response.data)
      return response.data
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Fehler beim Erstellen')
      throw err
    } finally {
      loading.value = false
    }
  }

  async function updateEvent(id: number, eventData: Partial<EventCreate>) {
    loading.value = true
    error.value = null
    try {
      // Prepare data in the format expected by the API
      const apiData: Partial<EventCreate> = {
        ...(eventData.member !== undefined && { member: eventData.member }),
        ...(eventData.type !== undefined && { type: eventData.type }),
        ...(eventData.datetime !== undefined && { datetime: eventData.datetime }),
        ...(eventData.notes !== undefined && { notes: eventData.notes || '' }),
        ...(eventData.parent_visible !== undefined && { parent_visible: eventData.parent_visible })
      }
      const response = await eventsApi.update(id, apiData)
      const index = events.value.findIndex(e => e.id === id)
      if (index !== -1) {
        events.value[index] = response.data
      }
      const serviceIndex = serviceEvents.value.findIndex(e => e.id === id)
      if (serviceIndex !== -1) serviceEvents.value[serviceIndex] = response.data
      if (eventData.notes !== undefined && id in revealedTexts.value) {
        revealedTexts.value = { ...revealedTexts.value, [id]: apiData.notes ?? '' }
      }
      return response.data
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Fehler beim Aktualisieren')
      throw err
    } finally {
      loading.value = false
    }
  }

  async function deleteEvent(id: number) {
    loading.value = true
    error.value = null
    try {
      await eventsApi.delete(id)
      events.value = events.value.filter(e => e.id !== id)
      serviceEvents.value = serviceEvents.value.filter(e => e.id !== id)
      forgetText(id)
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Fehler beim Löschen')
      throw err
    } finally {
      loading.value = false
    }
  }

  async function fetchEventsForService(serviceId: number) {
    error.value = null
    try {
      const response = await eventsApi.list({ service: serviceId, ordering: '-datetime', limit: 500 })
      serviceEvents.value = response.data.results || []
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Rückmeldungen konnten nicht geladen werden')
    }
    return serviceEvents.value
  }

  /**
   * Loads the text of an entry. For entries shown to parents the API client asks for a fresh
   * confirmation and the server logs the disclosure. Returns whether the text is available.
   */
  async function revealText(id: number) {
    revealing.value = id
    error.value = null
    try {
      const response = await eventsApi.text(id)
      revealedTexts.value = { ...revealedTexts.value, [id]: response.data.notes }
      return true
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Der Text konnte nicht eingeblendet werden')
      return false
    } finally {
      revealing.value = null
    }
  }

  function forgetText(id?: number) {
    if (id === undefined) {
      revealedTexts.value = {}
      return
    }
    const { [id]: _removed, ...rest } = revealedTexts.value
    revealedTexts.value = rest
  }

  async function updateEventType(id: number, data: Partial<EventTypeCreate>) {
    error.value = null
    try {
      const response = await eventTypesApi.update(id, data)
      const index = eventTypes.value.findIndex(t => t.id === id)
      if (index !== -1) eventTypes.value[index] = response.data
      return response.data
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Eintragstyp konnte nicht gespeichert werden')
      throw err
    }
  }

  function clearEvents() {
    events.value = []
    serviceEvents.value = []
    revealedTexts.value = {}
    eventTypes.value = []
    eventTypesDepartmentContext.value = undefined
    error.value = null
  }

  return {
    // State
    events,
    eventTypes,
    loading,
    error,
    serviceEvents,
    revealedTexts,
    revealing,
    
    // Getters
    eventTypeOptions,
    getEventsByMember,
    eventCount,
    
    // Actions
    fetchEventTypes,
    invalidateEventTypesCache,
    fetchEventsForMember,
    createEvent,
    updateEvent,
    deleteEvent,
    fetchEventsForService,
    revealText,
    forgetText,
    updateEventType,
    clearEvents
  }
})
