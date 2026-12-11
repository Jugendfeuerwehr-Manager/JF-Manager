import { describe, it, expect, beforeEach, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { createRouter, createMemoryHistory } from 'vue-router'
import App from '../App.vue'
import { disableDevicePush, discardForeignDevicePush } from '@/utils/pwa'

vi.mock('@/utils/pwa', () => ({
  disableDevicePush: vi.fn().mockResolvedValue(undefined),
  discardForeignDevicePush: vi.fn().mockResolvedValue(undefined),
}))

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

  it('keeps the push subscription while the session is still loading (#51)', () => {
    mount(App, { global: { plugins: [pinia, router] } })

    expect(disableDevicePush).not.toHaveBeenCalled()
    expect(discardForeignDevicePush).not.toHaveBeenCalled()
  })
})
