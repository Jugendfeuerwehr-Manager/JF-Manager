import { defineComponent, h, ref } from 'vue'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import { describe, expect, it, vi } from 'vitest'
import { linkedId, useLinkedRecord } from '../useLinkedRecord'

const open = vi.fn()
const current = ref<number | null>(null)
const Page = defineComponent({
  setup() {
    useLinkedRecord('id', () => current.value, open)
    return () => h('div')
  },
})

describe('record named in the address', () => {
  it('opens another record on the same page, but neither the current one nor that of another page', async () => {
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [{ path: '/a', name: 'a', component: Page }, { path: '/b', name: 'b', component: Page }],
    })
    await router.push('/a?id=1')
    mount(Page, { global: { plugins: [router] } })
    current.value = 1
    await router.push('/a?id=2')
    await flushPromises()
    expect(open.mock.calls).toEqual([[2]])
    current.value = 2
    await router.push('/a')
    await router.push('/a?id=2')
    await router.push('/b?id=9')
    await flushPromises()
    expect(open).toHaveBeenCalledTimes(1)
  })

  it('accepts only ids', () => {
    expect(['7', '', 'x', '-1', undefined].map(linkedId)).toEqual([7, null, null, null, null])
  })
})
