import { describe, it, expect, beforeEach, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import { createPinia } from 'pinia'
import { createRouter, createMemoryHistory } from 'vue-router'
import App from '../App.vue'
import { useAuthStore } from '@/stores/auth'
import type { UserInfo } from '@/types/api'

const restore = vi.hoisted(() => vi.fn())
vi.mock('@/stores/devicePush', () => ({ useDevicePushStore: () => ({ restore }) }))

describe('App', () => {
  let pinia: ReturnType<typeof createPinia>
  let router: ReturnType<typeof createRouter>

  beforeEach(() => {
    pinia = createPinia()
    router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/', component: { template: '<div>Home</div>' } },
        { path: '/login', component: { template: '<div>Login</div>' } }
      ]
    })
  })

  it('mounts without errors', () => {
    const wrapper = mount(App, {
      global: {
        plugins: [pinia, router]
      }
    })
    
    expect(wrapper.exists()).toBe(true)
  })

  it('looks after push once the account is known, not before (#51, #132)', async () => {
    mount(App, { global: { plugins: [pinia, router] } })

    expect(restore).not.toHaveBeenCalled()
    useAuthStore(pinia).user = { id: 7 } as UserInfo
    await nextTick()
    expect(restore).toHaveBeenCalledWith(7)
  })
})
