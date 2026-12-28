import { describe, expect, it } from 'vitest'
import { defineComponent, nextTick } from 'vue'
import { mount, flushPromises } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import { useLibraryQuery } from '../useLibraryQuery'

async function setup(path: string) {
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/library', component: { template: '<div />' } }] })
  await router.push(path)
  let state!: ReturnType<typeof useLibraryQuery>
  mount(defineComponent({ setup() { state = useLibraryQuery(); return () => null } }), { global: { plugins: [router] } })
  return { router, state }
}

describe('useLibraryQuery', () => {
  it('reads filters from the URL and ignores unknown values', async () => {
    const { state } = await setup('/library?q=knoten&category=3&tag=1&tag=x&duration=short&duration=huge&usage=stale&sort=evil&page=2&view=list')
    expect(state.search.value).toBe('knoten')
    expect(state.category.value).toBe(3)
    expect(state.tags.value).toEqual([1])
    expect(state.duration.value).toEqual(['short'])
    expect(state.usage.value).toEqual(['stale'])
    expect(state.ordering.value).toBe('-last_used_date')
    expect(state.apiQuery.value).toMatchObject({ search: 'knoten', category: 3, tag: [1], offset: 24 })
    expect(state.view.value).toBe('list')
    expect(state.filterCount.value).toBe(4)
  })

  it('writes changes back, keeps unrelated keys and starts again on page 1', async () => {
    const { router, state } = await setup('/library?page=3&block=9')
    state.tags.value = [5]
    await nextTick()
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ block: '9', tag: ['5'] })
    state.reset()
    await nextTick()
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ block: '9' })
  })
})
