import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import OidcMfaFields from '../molecules/OidcMfaFields.vue'
import type { OIDCAcrMapping } from '@/types/oidc'

const levels: OIDCAcrMapping[] = [{ acr_value: 'aal1', level: 'aal1' }, { acr_value: 'aal2', level: 'aal2' }]
const render = (props: Record<string, unknown> = {}) => mount(OidcMfaFields, {
  props: { mode: 'local', stepUpAcr: '', mappings: [], allowed: true, ...props },
  global: { plugins: [PrimeVue] },
})

describe('OidcMfaFields', () => {
  it('stays locked and names the host command until the operator allows delegation', () => {
    const wrapper = render({ allowed: false })
    expect(wrapper.text()).toContain('jfctl config set OIDC_ALLOW_MFA_DELEGATION true')
    expect(wrapper.get('#oidc_mfa_mode').attributes('disabled')).toBeDefined()
  })

  it('lets a withdrawn delegation be switched back to local', () => {
    const wrapper = render({ allowed: false, mode: 'provider_amr' })
    expect(wrapper.get('#oidc_mfa_mode').attributes('disabled')).toBeUndefined()
    expect(wrapper.text()).toContain('Ohne Freischaltung wirkt das nicht')
    expect(wrapper.get('option[value="provider_acr"]').attributes('disabled')).toBeDefined()
  })

  it('proposes levels when acr is chosen', async () => {
    const wrapper = render()
    await wrapper.get('#oidc_mfa_mode').setValue('provider_acr')
    expect(wrapper.emitted('update:mode')).toEqual([['provider_acr']])
    expect(wrapper.emitted('update:mappings')).toEqual([[levels]])
    expect(wrapper.emitted('update:stepUpAcr')).toEqual([['aal2']])
  })

  it('only offers two-factor values for the request and follows a renamed value', async () => {
    const wrapper = render({ mode: 'provider_acr', mappings: levels, stepUpAcr: 'aal2' })
    expect(wrapper.findAll('#oidc_step_up_acr option').map(option => option.attributes('value'))).toEqual(['', 'aal2'])
    await wrapper.get('input[aria-label="acr-Wert 2"]').setValue('gold')
    expect(wrapper.emitted('update:stepUpAcr')).toEqual([['gold']])
    await wrapper.get('select[aria-label="Bedeutung von acr-Wert 2"]').setValue('aal1')
    expect(wrapper.emitted('update:stepUpAcr')?.[1]).toEqual([''])
  })
})
