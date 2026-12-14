import { describe, expect, it } from 'vitest'
import { defineComponent, h, nextTick, ref } from 'vue'
import { mount } from '@vue/test-utils'
import OverviewHeader from '../OverviewHeader.vue'

const RouterLink = { props: ['to'], template: '<a :href="typeof to === \'string\' ? to : to.name"><slot /></a>' }
const global = { stubs: { RouterLink } }

describe('OverviewHeader', () => {
  it('renders title, subtitle and the eyebrow without a back link on overview pages', () => {
    const wrapper = mount(OverviewHeader, { props: { title: 'Dienstbuch', subtitle: 'Dienste planen', eyebrow: 'Verwaltung' }, global })
    expect(wrapper.get('h1').text()).toBe('Dienstbuch')
    expect(wrapper.get('.overview-header__subtitle').text()).toBe('Dienste planen')
    expect(wrapper.get('.overview-header__eyebrow').text()).toBe('Verwaltung')
    expect(wrapper.find('a').exists()).toBe(false)
  })

  it('gives detail pages the shared back link next to the eyebrow', () => {
    const wrapper = mount(OverviewHeader, {
      props: { title: 'Stationsausbildung', eyebrow: 'Do., 10.12.2026', backTo: { name: 'servicebook' }, backLabel: 'Dienstbuch' },
      global,
    })
    const link = wrapper.get('.overview-header__eyebrow a')
    expect(link.text()).toBe('Dienstbuch')
    expect(link.attributes('href')).toBe('servicebook')
    expect(wrapper.get('.overview-header__eyebrow').text()).toContain('Do., 10.12.2026')
  })

  it('shows actions that only appear after the page has loaded', async () => {
    const loaded = ref(false)
    const Page = defineComponent({
      setup: () => () =>
        h(OverviewHeader, { title: 'Bestellung' }, loaded.value ? { actions: () => h('button', 'Bearbeiten') } : {}),
    })
    const wrapper = mount(Page, { global })
    expect(wrapper.find('.overview-header__actions').exists()).toBe(false)
    loaded.value = true
    await nextTick()
    expect(wrapper.get('.overview-header__actions button').text()).toBe('Bearbeiten')
  })
})
