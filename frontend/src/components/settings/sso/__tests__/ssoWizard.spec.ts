import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import ConfirmationService from 'primevue/confirmationservice'
import ToastService from 'primevue/toastservice'

const { api, general } = vi.hoisted(() => ({
  api: {
    getSettings: vi.fn(), updateSettings: vi.fn(), testDiscovery: vi.fn(), startTrial: vi.fn(),
    takeTrialReport: vi.fn(), setupStatus: vi.fn(), listGroupMappings: vi.fn(),
  },
  general: vi.fn(),
}))
vi.mock('@/api/oidc', () => ({ oidcApi: api }))
vi.mock('@/api/settings', () => ({ default: { updateByCategory: general, getByCategory: general }, settingsApi: { updateByCategory: general, getByCategory: general } }))

import type { OIDCGroupMapping, OIDCSettings, TrialFactorResult, TrialSuccess } from '@/types/oidc'
import type { SettingsPermissions } from '@/types/settings'
import { useSettingsStore } from '@/stores/settings'
import { useSsoSetupStore } from '@/stores/ssoSetup'
import { guessProvider, PROVIDER_GUIDES } from '../providerGuides'
import OidcGroupMappings from '../organisms/OidcGroupMappings.vue'
import SsoActivationStep from '../organisms/SsoActivationStep.vue'
import SsoFactorStep from '../organisms/SsoFactorStep.vue'
import SsoSetupWizard from '../organisms/SsoSetupWizard.vue'
import TrialLogin from '../molecules/TrialLogin.vue'

const ISSUER = 'https://idp.example/realms/jf'
const settings = (change: Partial<OIDCSettings> = {}): OIDCSettings => ({
  enabled: false, provider_name: 'Keycloak', issuer_url: ISSUER, client_id: 'jf', has_client_secret: true,
  callback_url: 'https://jf.example/cb/', backchannel_logout_url: 'https://jf.example/out/', scope: 'openid', groups_claim: 'groups',
  staff_group: '', admin_group: '', require_group_mapping: false, hide_local_login: false, mfa_mode: 'local',
  step_up_acr: '', acr_mappings: [], mfa_delegation_allowed: true, ...change,
})
const success = (change: Partial<TrialSuccess> = {}): TrialSuccess => ({
  ok: true, claims: ['sub'], values: {}, groups_claim: 'groups', groups_sent: true, groups: ['jf-wache1'], unmapped_groups: [],
  account: 'new', account_problem: '', account_problem_text: '', roles: [], superuser: false, staff: false, privileged: false,
  second_factor_required: false, ...change,
})
const factorResult = (change: Partial<TrialFactorResult>) =>
  success({ factor: { accepted: true, problem: '', confirmations: 1, required: 2, ...change } })
const mapping = (change: Partial<OIDCGroupMapping> = {}): OIDCGroupMapping => ({
  id: 1, group_claim_value: 'jf-wache1', department: 1, department_name: 'Wache 1', auth_group_ids: [],
  auth_groups: [{ id: 1, name: 'role:supervisor', role_name: 'Betreuer' }], revoke_on_mismatch: true, privileged: false, ...change,
})
const options = {
  global: {
    plugins: [PrimeVue, ConfirmationService, ToastService],
    stubs: { RouterLink: { template: '<a><slot /></a>' } },
  },
}
const stepButtons = (wrapper: ReturnType<typeof mount>) => wrapper.findAll('.steps button').map(button => button.attributes('disabled') === undefined)
const button = (wrapper: ReturnType<typeof mount>, text: string) => wrapper.findAll('button').find(item => item.text().includes(text))

describe('SSO setup assistant', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    setActivePinia(createPinia())
    useSettingsStore().permissions = { categories: { oidc: { can_view: true, can_change: true } } } as unknown as SettingsPermissions
    api.setupStatus.mockResolvedValue({ data: { emergency_admin: true, superuser_from_claim: true } })
    api.listGroupMappings.mockResolvedValue({ data: [mapping()] })
  })

  async function wizard(change: Partial<OIDCSettings> = {}) {
    api.getSettings.mockResolvedValue({ data: settings(change) })
    const wrapper = mount(SsoSetupWizard, options)
    await flushPromises()
    return wrapper
  }

  it('saves OIDC settings only through their own endpoint', async () => {
    api.updateSettings.mockResolvedValue({ data: settings({ provider_name: 'Neu' }) })
    await useSettingsStore().updateOidc({ provider_name: 'Neu' })
    expect(api.updateSettings).toHaveBeenCalledOnce()
    expect(general).not.toHaveBeenCalled()
    expect(useSettingsStore().oidc?.provider_name).toBe('Neu')
  })

  it('opens steps one after the other', async () => {
    const wrapper = await wizard({ issuer_url: '', client_id: '', has_client_secret: false })
    expect(stepButtons(wrapper)).toEqual([true, false, false, false, false, false, false])
    await wrapper.get('input[value="authentik"]').setValue()
    expect(stepButtons(wrapper).filter(Boolean)).toHaveLength(3)
  })

  it('unlocks the later steps with a trial login, but not if the address is unverified', async () => {
    const wrapper = await wizard()
    const store = useSsoSetupStore()
    expect(stepButtons(wrapper).filter(Boolean)).toHaveLength(4)
    store.report = success({ account: 'rejected', account_problem: 'email_unverified', account_problem_text: 'x' })
    await flushPromises()
    expect(stepButtons(wrapper).filter(Boolean)).toHaveLength(4)
    store.report = success({ account: 'rejected', account_problem: 'email_taken', account_problem_text: 'x' })
    await flushPromises()
    expect(stepButtons(wrapper).filter(Boolean)).toHaveLength(7)
  })

  it('drops the trial result when the connection changes', async () => {
    await wizard()
    const store = useSsoSetupStore()
    store.report = success()
    api.updateSettings.mockResolvedValue({ data: settings({ client_id: 'other' }) })
    expect(await store.saveConnection({ client_id: 'other' })).toBe(true)
    expect(store.report).toBeNull()
  })

  it('switches SSO on only with checked connection, trial login and emergency account', async () => {
    useSettingsStore().oidc = settings({ admin_group: 'jf-admin' })
    const store = useSsoSetupStore()
    Object.assign(store, { report: success(), checkedIssuer: ISSUER, discovery: { ok: true, checks: [] }, mappings: [mapping()] })
    api.setupStatus.mockResolvedValue({ data: { emergency_admin: false, superuser_from_claim: true } })
    const wrapper = mount(SsoActivationStep, options)
    await flushPromises()
    expect(button(wrapper, 'SSO einschalten')!.attributes('disabled')).toBeDefined()
    expect(wrapper.text()).toContain('OIDC_SUPERUSER_FROM_CLAIM false')
    store.status = { emergency_admin: true, superuser_from_claim: false }
    await flushPromises()
    expect(wrapper.text()).not.toContain('OIDC_SUPERUSER_FROM_CLAIM')
    api.updateSettings.mockResolvedValue({ data: settings({ enabled: true }) })
    await button(wrapper, 'SSO einschalten')!.trigger('click')
    await flushPromises()
    expect(api.updateSettings).toHaveBeenCalledWith({ enabled: true })
    expect(wrapper.text()).toContain('Mit Keycloak anmelden')
  })

  it('hands over the second factor only after two checks and the answer that both asked for the code', async () => {
    useSettingsStore().oidc = settings()
    const store = useSsoSetupStore()
    const wrapper = mount(SsoFactorStep, { ...options, props: { guide: PROVIDER_GUIDES.keycloak } })
    await wrapper.get('#oidc_mfa_mode').setValue('provider_acr')
    const trial = () => wrapper.findComponent(TrialLogin)
    expect(trial().props('factor')).toMatchObject({ mfa_mode: 'provider_acr', step_up_acr: 'aal2' })
    trial().vm.$emit('report', factorResult({}))
    await flushPromises()
    expect(trial().props('disabled')).toBe(true) // waits until max_age has passed
    expect(wrapper.text()).not.toContain('beide Male nach dem Code gefragt')
    trial().vm.$emit('report', factorResult({ confirmations: 2 }))
    await flushPromises()
    expect(button(wrapper, 'Anmeldedienst prüfen lassen')).toBeUndefined()

    await button(wrapper, 'Nein')!.trigger('click')
    expect(wrapper.text()).toContain('Max Age')
    expect(store.factorReport).toBeNull()

    trial().vm.$emit('report', factorResult({ confirmations: 2 }))
    await flushPromises()
    await button(wrapper, 'Ja, beide Male')!.trigger('click')
    api.updateSettings.mockResolvedValue({ data: settings({ mfa_mode: 'provider_acr' }) })
    await button(wrapper, 'Anmeldedienst prüfen lassen')!.trigger('click')
    await flushPromises()
    expect(api.updateSettings).toHaveBeenCalledWith(expect.objectContaining({ mfa_mode: 'provider_acr', step_up_acr: 'aal2' }))
    expect(wrapper.text()).toContain('Gespeichert')
  })

  it('forgets a check when the tested settings change', async () => {
    useSettingsStore().oidc = settings()
    const wrapper = mount(SsoFactorStep, { ...options, props: { guide: PROVIDER_GUIDES.authentik } })
    await wrapper.get('#oidc_mfa_mode').setValue('provider_amr')
    wrapper.findComponent(TrialLogin).vm.$emit('report', factorResult({ confirmations: 2 }))
    await flushPromises()
    await wrapper.get('#oidc_mfa_mode').setValue('provider_acr')
    expect(useSsoSetupStore().factorReport).toBeNull()
    expect(button(wrapper, 'Ja, beide Male')).toBeUndefined()
  })

  it('stays locked without the release on the host', async () => {
    useSettingsStore().oidc = settings({ mfa_delegation_allowed: false })
    const wrapper = mount(SsoFactorStep, { ...options, props: { guide: PROVIDER_GUIDES.keycloak } })
    expect(wrapper.get('#oidc_mfa_mode').attributes('disabled')).toBeDefined()
    expect(wrapper.findComponent(TrialLogin).exists()).toBe(false)
  })

  it('previews groups with role names people know and warns about risky mappings', async () => {
    api.listGroupMappings.mockResolvedValue({ data: [mapping({ privileged: true, revoke_on_mismatch: false }), mapping({ id: 2, group_claim_value: 'all', department: null, department_name: '' })] })
    const wrapper = mount(OidcGroupMappings, { ...options, props: { canEdit: true, groups: ['jf-wache1', 'chor', 'jf-admin'], knownGroups: ['jf-admin'] } })
    await flushPromises()
    const rows = wrapper.findAll('.preview li').map(row => row.text())
    expect(rows[0]).toContain('Wache 1: Betreuer')
    expect(rows[1]).toContain('keine Zuordnung')
    expect(rows[2]).toContain('Admin- oder Staff-Gruppe')
    expect(wrapper.text()).toContain('Vergibt Verwaltungsrechte')
    expect(wrapper.text()).toContain('auch wenn die Person die Gruppe verlässt')
    expect(wrapper.text()).toContain('Gilt für die ganze Organisation')
    expect(wrapper.text()).not.toContain('role:supervisor')
  })

  it('recognises the provider of a stored connection', () => {
    expect(guessProvider('')).toBeNull()
    expect(guessProvider(ISSUER)).toBe('keycloak')
    expect(guessProvider('https://a.example/application/o/jf/')).toBe('authentik')
    expect(guessProvider('https://cloud.example')).toBe('generic')
  })
})
