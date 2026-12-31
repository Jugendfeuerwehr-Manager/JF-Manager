import apiClient from './index'
import type { PushChoice } from '@/types/push'

export interface PushConfig { enabled: boolean, public_key: string }

export const pushApi = {
  config() {
    return apiClient.get<PushConfig>('/push/config/')
  },
  status(endpoint: string) {
    return apiClient.get<PushChoice & { subscribed: boolean }>('/push/subscription/', { params: { endpoint } })
  },
  subscribe(subscription: PushSubscriptionJSON, choice: PushChoice) {
    return apiClient.post<{ subscribed: boolean }>('/push/subscription/', { ...subscription, ...choice })
  },
  unsubscribe(endpoint: string) {
    return apiClient.delete('/push/subscription/', { data: { endpoint } })
  },
  test(endpoint: string | undefined) {
    return apiClient.post('/push/test/', { endpoint })
  },
}
