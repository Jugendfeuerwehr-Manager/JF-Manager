/**
 * Orders Pinia Store
 * 
 * Manages orders state and operations
 */

import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { ordersApi } from '@/api/orders'
import type {
  Order,
  OrderCreate,
  OrderUpdate,
  OrderListParams,
  OrderStatistics,
  QuickOrderCreate
} from '@/types/orders'
import { getApiErrorMessage } from '@/utils/apiError'
import { cachedLoader } from '@/utils/responseCache'

export const useOrdersStore = defineStore('orders', () => {
  // State
  const orders = ref<Order[]>([])
  const currentOrder = ref<Order | null>(null)
  const statistics = ref<OrderStatistics | null>(null)
  const loading = ref(false)
  const error = ref<string | null>(null)
  const pagination = ref({
    count: 0,
    next: null as string | null,
    previous: null as string | null
  })

  // Computed
  const ordersCount = computed(() => pagination.value.count)
  const hasOrders = computed(() => orders.value.length > 0)
  const isLoading = computed(() => loading.value)
  
  const ordersByMember = computed(() => {
    const grouped: Record<number, Order[]> = {}
    orders.value.forEach(order => {
      if (!grouped[order.member]) {
        grouped[order.member] = []
      }
      grouped[order.member]!.push(order)
    })
    return grouped
  })

  // Actions
  const loadOrders = cachedLoader({
    name: 'orders',
    request: (params?: OrderListParams) => ordersApi.list(params),
    apply: (data) => {
      orders.value = data.results
      pagination.value = {
        count: data.count,
        next: data.next,
        previous: data.previous
      }
    },
    loading,
    error,
    message: 'Bestellungen konnten nicht geladen werden',
  })

  async function fetchOrders(params?: OrderListParams) {
    await loadOrders(params)
    return orders.value
  }

  /** The order page only shows the order, so the kept answer may open it. Forms use fetchOrder. */
  const loadOrder = cachedLoader({
    name: 'order',
    request: (id: number) => ordersApi.getWithHistory(id),
    apply: (data) => { currentOrder.value = data },
    loading,
    error,
    message: 'Bestellung konnte nicht geladen werden',
  })

  async function fetchOrder(id: number, withHistory: boolean = false) {
    if (withHistory) {
      await loadOrder(id)
      return currentOrder.value
    }
    loading.value = true
    error.value = null
    
    try {
      const response = await ordersApi.get(id)
      currentOrder.value = response.data
      return currentOrder.value
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Bestellung konnte nicht geladen werden')
      throw err
    } finally {
      loading.value = false
    }
  }

  async function createOrder(data: OrderCreate) {
    loading.value = true
    error.value = null
    
    try {
      const response = await ordersApi.create(data)
      orders.value.unshift(response.data)
      currentOrder.value = response.data
      pagination.value.count++
      return response.data
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Bestellung konnte nicht angelegt werden')
      throw err
    } finally {
      loading.value = false
    }
  }

  async function quickCreateOrder(data: QuickOrderCreate) {
    loading.value = true
    error.value = null
    
    try {
      const response = await ordersApi.quickCreate(data)
      orders.value.unshift(response.data)
      currentOrder.value = response.data
      pagination.value.count++
      return response.data
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Schnellbestellung konnte nicht angelegt werden')
      throw err
    } finally {
      loading.value = false
    }
  }

  async function updateOrder(id: number, data: OrderUpdate) {
    loading.value = true
    error.value = null
    
    try {
      const response = await ordersApi.update(id, data)
      
      // Update in list
      const index = orders.value.findIndex(o => o.id === id)
      if (index !== -1) {
        orders.value[index] = response.data
      }
      
      // Update current order if it's the one being updated
      if (currentOrder.value?.id === id) {
        currentOrder.value = response.data
      }
      
      return response.data
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Bestellung konnte nicht gespeichert werden')
      throw err
    } finally {
      loading.value = false
    }
  }

  async function deleteOrder(id: number) {
    loading.value = true
    error.value = null
    
    try {
      await ordersApi.delete(id)
      
      // Remove from list
      orders.value = orders.value.filter(o => o.id !== id)
      
      // Clear current order if it's the one being deleted
      if (currentOrder.value?.id === id) {
        currentOrder.value = null
      }
      
      pagination.value.count--
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Bestellung konnte nicht gelöscht werden')
      throw err
    } finally {
      loading.value = false
    }
  }

  async function fetchStatistics(params?: OrderListParams) {
    loading.value = true
    error.value = null
    
    try {
      const response = await ordersApi.getStatistics(params)
      statistics.value = response.data
      return statistics.value
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Statistik konnte nicht geladen werden')
      throw err
    } finally {
      loading.value = false
    }
  }

  async function fetchRecentOrders(limit: number = 10) {
    loading.value = true
    error.value = null
    
    try {
      const response = await ordersApi.getRecent(limit)
      return response.data
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Letzte Bestellungen konnten nicht geladen werden')
      throw err
    } finally {
      loading.value = false
    }
  }

  async function fetchPendingOrders() {
    loading.value = true
    error.value = null
    
    try {
      const response = await ordersApi.getPending()
      return response.data
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Offene Bestellungen konnten nicht geladen werden')
      throw err
    } finally {
      loading.value = false
    }
  }

  async function fetchOrdersByMember(memberId: number) {
    loading.value = true
    error.value = null
    
    try {
      const response = await ordersApi.getByMember(memberId)
      return response.data
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Bestellungen des Mitglieds konnten nicht geladen werden')
      throw err
    } finally {
      loading.value = false
    }
  }

  async function exportOrders(params?: OrderListParams) {
    loading.value = true
    error.value = null
    
    try {
      const response = await ordersApi.export(params)
      
      // Create download link
      const blob = new Blob([response.data], { type: 'text/csv' })
      const url = window.URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = `orders_${new Date().toISOString().split('T')[0]}.csv`
      link.click()
      window.URL.revokeObjectURL(url)
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Bestellungen konnten nicht exportiert werden')
      throw err
    } finally {
      loading.value = false
    }
  }

  async function sendSummary(data: {
    recipient_email: string
    include_notes?: boolean
    group_by_category?: boolean
    additional_notes?: string
  }) {
    loading.value = true
    error.value = null
    
    try {
      const response = await ordersApi.sendSummary(data)
      // Note: The backend updates order statuses from NEW to ORDERED
      // The calling component should refresh the orders list to reflect changes
      return response.data
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Bestellübersicht konnte nicht gesendet werden')
      throw err
    } finally {
      loading.value = false
    }
  }

  function clearError() {
    error.value = null
  }

  function clearCurrentOrder() {
    currentOrder.value = null
  }

  function reset() {
    orders.value = []
    currentOrder.value = null
    statistics.value = null
    loading.value = false
    error.value = null
    pagination.value = {
      count: 0,
      next: null,
      previous: null
    }
  }

  return {
    // State
    orders,
    currentOrder,
    statistics,
    loading,
    error,
    pagination,
    
    // Computed
    ordersCount,
    hasOrders,
    isLoading,
    ordersByMember,
    
    // Actions
    fetchOrders,
    prefetchOrders: loadOrders.prefetch,
    fetchOrder,
    createOrder,
    quickCreateOrder,
    updateOrder,
    deleteOrder,
    fetchStatistics,
    fetchRecentOrders,
    fetchPendingOrders,
    fetchOrdersByMember,
    exportOrders,
    sendSummary,
    clearError,
    clearCurrentOrder,
    reset
  }
})
