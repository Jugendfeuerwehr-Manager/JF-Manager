import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { membersApi, parentsApi, type Parent, type ParentCreate, type MemberListParams } from '@/api/members'
import { getApiErrorMessage } from '@/utils/apiError'
import { cachedLoader, nextPage } from '@/utils/responseCache'

export const useParentsStore = defineStore('parents', () => {
  // State
  const parents = ref<Parent[]>([])
  const currentParent = ref<Parent | null>(null)
  const loading = ref(false)
  const error = ref<string | null>(null)
  const pagination = ref({
    count: 0,
    next: null as string | null,
    previous: null as string | null
  })
  /** Members a parent can be linked to; kept apart from the members list state. */
  const childOptions = ref<{ label: string; value: number }[]>([])
  const childOptionsLoading = ref(false)

  // Computed
  const parentOptions = computed(() => 
    parents.value.map(p => ({ 
      label: p.full_name, 
      value: p.id 
    }))
  )

  const allParentEmails = computed(() => {
    const emails: string[] = []
    parents.value.forEach(parent => {
      if (parent.email) emails.push(parent.email)
      if (parent.email2) emails.push(parent.email2)
    })
    return emails.filter(email => email.trim() !== '')
  })

  const emailAllParentsLink = computed(() => {
    const emails = allParentEmails.value
    if (emails.length === 0) return ''
    return `mailto:?bcc=${encodeURIComponent(emails.join(','))}`
  })

  // Actions
  const loadParents = cachedLoader({
    name: 'parents',
    request: (params?: MemberListParams) => parentsApi.list(params),
    apply: (data) => {
      parents.value = data.results
      pagination.value = {
        count: data.count,
        next: data.next,
        previous: data.previous
      }
    },
    loading,
    error,
    message: 'Elternteile konnten nicht geladen werden',
    next: nextPage,
  })

  async function fetchParents(params?: MemberListParams) {
    await loadParents(params)
  }

  async function fetchChildOptions() {
    childOptionsLoading.value = true
    try {
      const response = await membersApi.list({ limit: 1000, ordering: 'lastname,name' })
      childOptions.value = response.data.results.map((member) => ({ label: member.full_name, value: member.id }))
      return childOptions.value
    } finally {
      childOptionsLoading.value = false
    }
  }

  async function fetchParentById(id: number) {
    loading.value = true
    error.value = null

    try {
      const response = await parentsApi.get(id)
      currentParent.value = response.data
      return response.data
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Elternteil konnte nicht geladen werden')
      throw err
    } finally {
      loading.value = false
    }
  }

  async function createParent(data: ParentCreate) {
    loading.value = true
    error.value = null

    try {
      const response = await parentsApi.create(data)
      parents.value.unshift(response.data)
      return response.data
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Elternteil konnte nicht angelegt werden')
      throw err
    } finally {
      loading.value = false
    }
  }

  async function updateParent(id: number, data: Partial<ParentCreate>) {
    loading.value = true
    error.value = null

    try {
      const response = await parentsApi.update(id, data)
      const index = parents.value.findIndex((p) => p.id === id)
      if (index !== -1) {
        parents.value[index] = response.data
      }
      if (currentParent.value?.id === id) {
        currentParent.value = response.data
      }
      return response.data
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Elternteil konnte nicht gespeichert werden')
      throw err
    } finally {
      loading.value = false
    }
  }

  async function deleteParent(id: number) {
    loading.value = true
    error.value = null

    try {
      await parentsApi.delete(id)
      parents.value = parents.value.filter((p) => p.id !== id)
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Elternteil konnte nicht gelöscht werden')
      throw err
    } finally {
      loading.value = false
    }
  }

  return {
    // State
    parents,
    currentParent,
    loading,
    error,
    pagination,
    childOptions,
    childOptionsLoading,
    // Computed
    parentOptions,
    allParentEmails,
    emailAllParentsLink,
    // Actions
    fetchParents,
    prefetchParents: loadParents.prefetch,
    fetchChildOptions,
    fetchParentById,
    createParent,
    updateParent,
    deleteParent,
    resetStore: () => {
      parents.value = []
      currentParent.value = null
      error.value = null
      pagination.value = {
        count: 0,
        next: null,
        previous: null
      }
    }
  }
})
