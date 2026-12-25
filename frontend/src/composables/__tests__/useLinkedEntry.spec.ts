import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { defineComponent, reactive, ref } from 'vue'
import { useLinkedEntry } from '../useLinkedEntry'

const { route } = vi.hoisted(() => ({ route: { query: {} as Record<string, string> } }))
vi.mock('vue-router', async () => {
  const { reactive } = await import('vue')
  return { useRoute: () => reactive(route) }
})

const ready = ref(false)
const Page = defineComponent({
  setup: () => ({ ready, linkedId: useLinkedEntry('group', ready) }),
  template: '<ul v-if="ready"><li v-for="id in [4, 5]" :key="id" :data-entry="id" :class="{ linked: linkedId === id }" /></ul>',
})

describe('entry linked from the search', () => {
  const scrolled = vi.fn()
  beforeEach(() => {
    ready.value = false
    reactive(route).query = {}
    scrolled.mockReset()
    Element.prototype.scrollIntoView = function () { scrolled(this.getAttribute('data-entry')) }
  })

  it('is marked and scrolled into view once the list is loaded, also for the next link', async () => {
    reactive(route).query = { group: '5' }
    const page = mount(Page, { attachTo: document.body })
    await flushPromises()
    expect(scrolled).not.toHaveBeenCalled()
    ready.value = true
    await flushPromises()
    expect(scrolled.mock.calls).toEqual([['5']])
    expect(page.findAll('.linked')).toHaveLength(1)
    reactive(route).query = { group: '4' }
    await flushPromises()
    expect(scrolled).toHaveBeenLastCalledWith('4')
    page.unmount()
  })

  it.each(['', 'x', '-1'])('ignores "%s"', async (group) => {
    reactive(route).query = { group }
    ready.value = true
    const page = mount(Page, { attachTo: document.body })
    await flushPromises()
    expect(scrolled).not.toHaveBeenCalled()
    page.unmount()
  })
})
