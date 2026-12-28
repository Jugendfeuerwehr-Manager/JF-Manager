import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import RulePreview from '../RulePreview.vue'

describe('RulePreview', () => {
  const base = { summary: '', total: 41, eligible: 0, excluded: [{ member_id: 1, name: 'Anna Muster', reasons: ['Qualifikation ‚Maschinist‘ fehlt'] }], errors: {}, audience_notice: null }
  it('hints at zero matches and lists exclusions with reasons', () => {
    const wrapper = mount(RulePreview, { props: { preview: base } })
    expect(wrapper.text()).toContain('Niemand erfüllt diese Voraussetzungen')
    expect(wrapper.text()).toContain('Ausgeschlossen (1)')
    expect(wrapper.text()).toContain('Qualifikation ‚Maschinist‘ fehlt')
  })
  it('names the higher qualification that fulfils a requirement', () => {
    const substituted = [{ member_id: 2, name: 'Ben Beispiel', notes: ['Qualifikation ‚Truppmann‘ erfüllt durch ‚Truppführer‘'] }]
    const wrapper = mount(RulePreview, { props: { preview: { ...base, eligible: 1, substituted } } })
    expect(wrapper.text()).toContain('Erfüllt durch höhere Qualifikation (1)')
    expect(wrapper.text()).toContain('erfüllt durch ‚Truppführer‘')
  })
  it('waits for valid conditions while rule errors exist', () => {
    const wrapper = mount(RulePreview, { props: { preview: base, errors: { 'rules[0].max': 'x' } } })
    expect(wrapper.text()).toContain('sobald alle Bedingungen gültig sind')
    expect(wrapper.text()).not.toContain('Ausgeschlossen')
  })
})
