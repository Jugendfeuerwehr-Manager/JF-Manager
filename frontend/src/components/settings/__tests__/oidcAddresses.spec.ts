import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'
import OidcAddresses from '../molecules/OidcAddresses.vue'

const props = { callbackUrl: 'https://jf.example.org/callback/', logoutUrl: 'https://jf.example.org/logout/' }

describe('OidcAddresses', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('copies the logout address and says so', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined)
    vi.stubGlobal('navigator', { clipboard: { writeText } })
    const wrapper = mount(OidcAddresses, { props })
    await wrapper.findAll('button')[1]!.trigger('click')
    await flushPromises()
    expect(writeText).toHaveBeenCalledWith(props.logoutUrl)
    expect(wrapper.findAll('[role=status]')[1]!.text()).toContain('kopiert')
  })

  it('explains what to do if the browser refuses to copy', async () => {
    vi.stubGlobal('navigator', { clipboard: { writeText: vi.fn().mockRejectedValue(new Error('denied')) } })
    const wrapper = mount(OidcAddresses, { props })
    await wrapper.findAll('button')[0]!.trigger('click')
    await flushPromises()
    expect(wrapper.findAll('[role=status]')[0]!.text()).toContain('von Hand')
  })
})
