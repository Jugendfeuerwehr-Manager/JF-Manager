/** State of the SSO setup assistant and the group mappings it shares with the settings page. */
import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { departmentsApi } from '@/api/departments'
import { oidcApi } from '@/api/oidc'
import { listAssignableRoleGroups } from '@/api/role-templates'
import type {
  FactorSettings, OIDCDiscoveryResult, OIDCGroupMapping, OIDCGroupMappingCreate, OIDCSettings, OIDCSetupStatus,
  TrialReport, TrialSuccess,
} from '@/types/oidc'
import { getApiErrorMessage } from '@/utils/apiError'
import { useSettingsStore } from './settings'

/** Problems of the tested account only; the connection itself works. */
const ACCOUNT_ONLY = ['', 'no_mapping', 'email_taken', 'inactive']

export const useSsoSetupStore = defineStore('ssoSetup', () => {
  const settingsStore = useSettingsStore()
  const discovery = ref<OIDCDiscoveryResult | null>(null)
  const checkedIssuer = ref('')
  const report = ref<TrialReport | null>(null)
  const factorReport = ref<TrialReport | null>(null)
  const status = ref<OIDCSetupStatus | null>(null)
  const mappings = ref<OIDCGroupMapping[]>([])
  const departments = ref<{ id: number; name: string }[]>([])
  const roleGroups = ref<{ id: number; name: string; scope: string }[]>([])
  const checking = ref(false)
  const saving = ref(false)
  const loadingMappings = ref(false)
  const error = ref<string | null>(null)

  const settings = computed(() => settingsStore.oidc)
  const connectionStored = computed(
    () => !!(settings.value?.issuer_url && settings.value.client_id && settings.value.has_client_secret),
  )
  const connectionUsable = computed(
    () => !!discovery.value?.ok && checkedIssuer.value === settings.value?.issuer_url
      && !discovery.value.checks?.some((check) => check.status === 'error'),
  )
  const trialReport = computed<TrialSuccess | null>(() => (report.value?.ok ? report.value : null))
  const trialPassed = computed(
    () => trialReport.value !== null && ACCOUNT_ONLY.includes(trialReport.value.account_problem),
  )
  /** Superuser rights can come from the provider; worth a warning. */
  const providerMakesSuperusers = computed(
    () => !!settings.value?.admin_group && status.value?.superuser_from_claim === true,
  )

  function reset() {
    discovery.value = null
    checkedIssuer.value = ''
    report.value = null
    factorReport.value = null
    error.value = null
  }

  async function load() {
    error.value = null
    try {
      await Promise.all([
        settingsStore.oidc ? null : settingsStore.fetchCategorySettings('oidc'),
        fetchStatus(),
        fetchMappings(),
      ])
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Die SSO-Einstellungen konnten nicht geladen werden.')
    }
  }

  async function fetchStatus() {
    status.value = (await oidcApi.setupStatus()).data
  }

  async function checkProvider(issuerUrl: string) {
    checking.value = true
    discovery.value = null
    try {
      discovery.value = (await oidcApi.testDiscovery(issuerUrl)).data
    } catch (err) {
      discovery.value = { ok: false, detail: getApiErrorMessage(err, 'Die Prüfung ist fehlgeschlagen.') }
    } finally {
      checkedIssuer.value = issuerUrl
      checking.value = false
    }
  }

  /** Saves part of the settings; false if the server refused (see `error`). */
  async function save(data: Partial<OIDCSettings>): Promise<boolean> {
    saving.value = true
    error.value = null
    try {
      await settingsStore.updateOidc(data)
      return true
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Die Einstellungen konnten nicht gespeichert werden.')
      return false
    } finally {
      saving.value = false
    }
  }

  async function saveConnection(data: Partial<OIDCSettings>): Promise<boolean> {
    if (!(await save(data))) return false
    // Results belong to the connection they were made with.
    report.value = null
    factorReport.value = null
    return true
  }

  async function saveFactor(factor: FactorSettings): Promise<boolean> {
    return save({ ...factor })
  }

  async function fetchMappings() {
    loadingMappings.value = true
    try {
      mappings.value = (await oidcApi.listGroupMappings()).data
    } finally {
      loadingMappings.value = false
    }
  }

  /** Departments and roles for a new mapping; loaded when first needed. */
  async function fetchMappingOptions() {
    const [departmentList, groups] = await Promise.all([
      departments.value.length ? departments.value : departmentsApi.list().then((response) => response.data.results),
      roleGroups.value.length ? roleGroups.value : listAssignableRoleGroups(),
    ])
    departments.value = departmentList
    roleGroups.value = groups
  }

  async function createMapping(data: OIDCGroupMappingCreate) {
    mappings.value.push((await oidcApi.createGroupMapping(data)).data)
  }

  async function deleteMapping(id: number) {
    await oidcApi.deleteGroupMapping(id)
    mappings.value = mappings.value.filter((mapping) => mapping.id !== id)
  }

  return {
    discovery, checkedIssuer, report, factorReport, status, mappings, departments, roleGroups,
    checking, saving, loadingMappings, error,
    settings, connectionStored, connectionUsable, trialReport, trialPassed, providerMakesSuperusers,
    reset, load, fetchStatus, checkProvider, save, saveConnection, saveFactor,
    fetchMappings, fetchMappingOptions, createMapping, deleteMapping,
  }
})
