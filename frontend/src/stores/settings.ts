/**
 * Settings Store
 * Pinia store for managing application settings
 */

import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { settingsApi } from '@/api/settings'
import { oidcApi } from '@/api/oidc'
import type {
  GeneralSettings,
  EmailSettings,
  MemberSettings,
  ServiceSettings,
  OrderSettings,
  LdapSettings,
  LdapBrowseRequest,
  LdapBrowseResult,
  LdapDepartmentRoleMapping,
  LdapDepartmentRoleMappingCreate,
  SettingsPermissions,
  SettingsCategory,
  SettingsNavGroup,
  SettingsPageId,
  SettingsTab,
  SettingsTopic,
} from '@/types/settings'
import type { OIDCSettings } from '@/types/oidc'
import { getApiErrorMessage } from '@/utils/apiError'

/** Which pages belong together; a topic with several pages shows them as tabs. */
const SETTINGS_GROUPS: { label: string; topics: { key: string; pages: SettingsPageId[]; title?: string; icon?: string; description?: string }[] }[] = [
  { label: 'Zugang', topics: [
    { key: 'people', pages: ['people'] },
    { key: 'roles', pages: ['roles'] },
    { key: 'departments', pages: ['departments'] },
    { key: 'sign-in', pages: ['security', 'ldap', 'oidc'], title: 'Anmeldung & Sicherheit', icon: 'pi pi-shield', description: 'Sitzungen, Single Sign-On, LDAP' },
  ] },
  { label: 'Organisation', topics: [
    { key: 'appearance', pages: ['general', 'vocabulary', 'login'], title: 'Auftritt', icon: 'pi pi-palette', description: 'Name, Logo, Farbe, Anmeldeseite, Bezeichnungen' },
    { key: 'modules', pages: ['modules'] },
    { key: 'privacy', pages: ['privacy'] },
    { key: 'setup', pages: ['setup', 'catalog'], title: 'Einrichtung', icon: 'pi pi-compass', description: 'Organisation Schritt für Schritt einrichten' },
  ] },
  { label: 'Arbeitsbereiche', topics: [
    { key: 'members', pages: ['member'], icon: 'pi pi-user', description: 'Status, Zusatzfelder, Gruppen, Abgleich' },
    { key: 'services', pages: ['service', 'training'], title: 'Dienste & Übungen', icon: 'pi pi-calendar', description: 'Zeiten, Rückmeldungen, Personenkreise' },
    { key: 'orders', pages: ['order'], description: 'Benachrichtigung an den Gerätewart' },
  ] },
  { label: 'Kommunikation', topics: [
    { key: 'messages', pages: ['email', 'push'], title: 'E-Mail & Push', icon: 'pi pi-envelope', description: 'Versand einrichten und testen' },
    { key: 'email-templates', pages: ['email-templates'], icon: 'pi pi-file-edit' },
  ] },
  { label: 'System', topics: [{ key: 'operations', pages: ['operations'] }, { key: 'log', pages: ['log'] }] },
]

export const useSettingsStore = defineStore('settings', () => {
  // ============================================================================
  // State
  // ============================================================================

  const general = ref<GeneralSettings | null>(null)
  const email = ref<EmailSettings | null>(null)
  const member = ref<MemberSettings | null>(null)
  const service = ref<ServiceSettings | null>(null)
  const order = ref<OrderSettings | null>(null)
  const ldap = ref<LdapSettings | null>(null)
  const oidc = ref<OIDCSettings | null>(null)
  const permissions = ref<SettingsPermissions | null>(null)
  const departmentMappings = ref<LdapDepartmentRoleMapping[]>([])
  
  const loading = ref(false)
  const error = ref<string | null>(null)

  // ============================================================================
  // Computed
  // ============================================================================

  const hasPermissions = computed(() => permissions.value !== null)
  
  const hasSettingsRight = computed(() => {
    if (!permissions.value) return false
    return permissions.value.can_view_all || 
      Object.values(permissions.value.categories).some(cat => cat.can_view)
  })

  /** Planners set answers, reminders and circles of their department without any settings right (#57). */
  const canOpenServiceSection = computed(() =>
    canViewCategory.value('service') || useAuthStore().hasPerm('training.can_manage_training')
  )

  /** Whether the settings page has at least one section for this account. */
  const canViewAnySettings = computed(() =>
    hasSettingsRight.value || (permissions.value !== null && canOpenServiceSection.value)
  )

  const canChangeAnySettings = computed(() => {
    if (!permissions.value) return false
    return permissions.value.can_change_all || 
      Object.values(permissions.value.categories).some(cat => cat.can_change)
  })

  const canViewCategory = computed(() => (category: SettingsCategory) => {
    if (!permissions.value) return false
    return permissions.value.can_view_all || 
      permissions.value.categories[category]?.can_view || false
  })

  const canChangeCategory = computed(() => (category: SettingsCategory) => {
    if (!permissions.value) return false
    return permissions.value.can_change_all || 
      permissions.value.categories[category]?.can_change || false
  })

  const equipmentManagerEmail = computed(() => order.value?.equipment_manager_email || '')

  const availableTabs = computed(() => {
    if (!permissions.value) return []
    
    const tabs: SettingsTab[] = []
    
    if (canViewCategory.value('general')) {
      tabs.push({
        id: 'general',
        title: 'Name & Farbe',
        icon: 'pi pi-palette',
        description: 'Name, Logo und Farbe der Organisation'
      })
    }
    
    if (canViewCategory.value('email')) {
      tabs.push({
        id: 'email',
        title: 'E-Mail',
        icon: 'pi pi-envelope',
        description: 'SMTP Server und E-Mail Konfiguration'
      })
    }
    
    if (canViewCategory.value('member')) {
      tabs.push({
        id: 'member',
        title: 'Mitglieder',
        icon: 'pi pi-users',
        description: 'Mitglieder-bezogene Einstellungen'
      })
    }
    
    if (canOpenServiceSection.value) {
      tabs.push({
        id: 'service',
        title: 'Dienste',
        icon: 'pi pi-calendar',
        description: 'Standardzeiten, Rückmeldungen und Erinnerungen'
      })
    }
    
    if (canViewCategory.value('order')) {
      tabs.push({
        id: 'order',
        title: 'Bestellungen',
        icon: 'pi pi-shopping-cart',
        description: 'Bestellungs-Benachrichtigungen'
      })
    }

    if (canViewCategory.value('ldap')) {
      tabs.push({
        id: 'ldap',
        title: 'LDAP',
        icon: 'pi pi-shield',
        description: 'LDAP Anmeldung und Gruppen-Synchronisation'
      })
    }

    if (canViewCategory.value('oidc')) {
      tabs.push({
        id: 'oidc',
        title: 'Single Sign-On',
        icon: 'pi pi-sign-in',
        description: 'Single Sign-On via OpenID Connect'
      })
    }
    
    // Email templates tab - check if user can change settings (editing templates)
    if (canChangeCategory.value('email')) {
      tabs.push({
        id: 'email-templates',
        title: 'E-Mail-Vorlagen',
        icon: 'pi pi-envelope',
        description: 'Inhalt und Gestaltung der automatischen E-Mails anpassen'
      })
    }
    
    for (const tab of [
      { id: 'setup' as const, title: 'Schritt für Schritt', icon: 'pi pi-compass', description: 'Organisation Schritt für Schritt einrichten' },
      { id: 'vocabulary' as const, title: 'Bezeichnungen', icon: 'pi pi-language', description: 'Module und Betreuende benennen' },
      { id: 'modules' as const, title: 'Module', icon: 'pi pi-th-large', description: 'Feuerwehr-Module ein- und ausschalten' },
      { id: 'login' as const, title: 'Anmeldeseite', icon: 'pi pi-sign-in', description: 'Texte der Anmeldeseite anpassen' },
      { id: 'training' as const, title: 'Übungsstandards', icon: 'pi pi-calendar', description: 'Zeiten und Bausteindauer für neue Übungen' },
      { id: 'security' as const, title: 'Sitzungen', icon: 'pi pi-shield', description: 'Wirksame Sicherheitsrichtlinien' },
      { id: 'push' as const, title: 'Push', icon: 'pi pi-bell', description: 'Push aktivieren und Versandschlüssel einrichten' },
      { id: 'privacy' as const, title: 'Datenschutz', icon: 'pi pi-lock', description: 'Impressum, Datenschutzerklärung und Fristen' },
      { id: 'catalog' as const, title: 'Alle Felder', icon: 'pi pi-list', description: 'Herkunft, Regeln und Speicherorte' },
    ]) {
      if (canViewCategory.value(tab.id) || (tab.id === 'catalog' && hasSettingsRight.value)) tabs.push(tab)
    }
    // Host status written by jfctl; read-only and reserved for system administration.
    if (permissions.value.can_view_all) {
      tabs.push({ id: 'operations', title: 'Betrieb', icon: 'pi pi-server', description: 'Version, Sicherung und Hintergrundaufgaben' })
    }
    return tabs
  })

  /** Pages with rights of their own: people, roles, departments, log. Everybody finds at least the own rights here. */
  const accessTabs = computed<SettingsTab[]>(() => {
    const auth = useAuthStore()
    const seesAccounts = auth.hasPerm('users.view_customuser')
    const assignsRoles = auth.hasPerm('departments.can_assign_roles') || auth.hasPerm('departments.can_delegate_roles')
    const tabs: SettingsTab[] = [seesAccounts || assignsRoles
      ? { id: 'people', title: 'Personen', icon: 'pi pi-users', description: 'Konten, Rollen und Rechte je Person' }
      : { id: 'people', title: 'Meine Rechte', icon: 'pi pi-shield', description: 'Was du in welcher Abteilung darfst' }]
    if (auth.hasPerm('departments.view_roletemplate')) {
      tabs.push({ id: 'roles', title: 'Rollen', icon: 'pi pi-id-card', description: 'Was Betreuer, Jugendleiter und andere dürfen' })
    }
    if (seesAccounts) {
      tabs.push({ id: 'departments', title: 'Abteilungen', icon: 'pi pi-building', description: 'Abteilungen und ihre Teams' })
    }
    if (auth.isOrgWide && auth.hasPerm('members.view_event')) {
      tabs.push({ id: 'log', title: 'Protokoll', icon: 'pi pi-list', description: 'Einträge aus Mitgliedern und Listen' })
    }
    return tabs
  })

  /** Navigation of the settings area: topics in groups, only what this account may open. */
  const navGroups = computed<SettingsNavGroup[]>(() => {
    const tabs = new Map<SettingsPageId, SettingsTab>([...accessTabs.value, ...availableTabs.value].map(tab => [tab.id, tab]))
    return SETTINGS_GROUPS
      .map(group => ({
        label: group.label,
        topics: group.topics.flatMap((topic): SettingsTopic[] => {
          const pages = topic.pages.flatMap(id => tabs.get(id) ?? [])
          const first = pages[0]
          if (!first) return []
          // A topic with one page takes over its texts unless the topic brings its own.
          return [{
            key: topic.key,
            title: topic.title ?? first.title,
            icon: topic.icon ?? first.icon,
            description: topic.description ?? first.description,
            to: `/settings/${first.id}`,
            pages,
          }]
        }),
      }))
      .filter(group => group.topics.length)
  })

  // ============================================================================
  // Actions
  // ============================================================================

  /**
   * Fetch user's settings permissions
   */
  async function fetchPermissions() {
    try {
      loading.value = true
      error.value = null
      
      const response = await settingsApi.getPermissions()
      permissions.value = response.data
      
      return permissions.value
    } catch (err: unknown) {
      const errorMessage = getApiErrorMessage(err, 'Berechtigungen konnten nicht geladen werden')
      error.value = errorMessage
      console.error('Error fetching permissions:', err)
      throw err
    } finally {
      loading.value = false
    }
  }

  /**
   * Fetch all settings
   */
  async function fetchAllSettings() {
    try {
      loading.value = true
      error.value = null
      
      const response = await settingsApi.getAll()
      const data = response.data
      
      if (data.general) general.value = data.general
      if (data.email) email.value = data.email
      if (data.member) member.value = data.member
      if (data.service) service.value = data.service
      if (data.order) order.value = data.order
      if (data.ldap) ldap.value = data.ldap
      if (data.oidc) oidc.value = data.oidc as unknown as OIDCSettings
      
      return data
    } catch (err: unknown) {
      const errorMessage = getApiErrorMessage(err, 'Einstellungen konnten nicht geladen werden')
      error.value = errorMessage
      console.error('Error fetching settings:', err)
      throw err
    } finally {
      loading.value = false
    }
  }

  /**
   * Fetch settings for a specific category
   */
  async function fetchCategorySettings(category: SettingsCategory) {
    try {
      loading.value = true
      error.value = null
      
      // OIDC has its own client; the general helper does not know this category.
      if (category === 'oidc') {
        oidc.value = (await oidcApi.getSettings()).data
        return oidc.value
      }
      const response = await settingsApi.getByCategory(category)
      
      // Update the appropriate ref
      switch (category) {
        case 'general':
          general.value = response.data as GeneralSettings
          break
        case 'email':
          email.value = response.data as EmailSettings
          break
        case 'member':
          member.value = response.data as MemberSettings
          break
        case 'service':
          service.value = response.data as ServiceSettings
          break
        case 'order':
          order.value = response.data as OrderSettings
          break
        case 'ldap':
          ldap.value = response.data as LdapSettings
          break
      }
      
      return response.data
    } catch (err: unknown) {
      const errorMessage = getApiErrorMessage(err, 'Einstellungen konnten nicht geladen werden')
      error.value = errorMessage
      console.error(`Error fetching ${category} settings:`, err)
      throw err
    } finally {
      loading.value = false
    }
  }

  /**
   * Update settings for a specific category
   */
  async function updateCategorySettings(category: SettingsCategory, data: Record<string, unknown>) {
    try {
      loading.value = true
      error.value = null
      
      if (category === 'oidc') {
        oidc.value = (await oidcApi.updateSettings(data as Partial<OIDCSettings>)).data
        return oidc.value
      }
      const response = await settingsApi.updateByCategory(category, data)
      
      // Update the appropriate ref
      switch (category) {
        case 'general':
          general.value = response.data as GeneralSettings
          break
        case 'email':
          email.value = response.data as EmailSettings
          break
        case 'member':
          member.value = response.data as MemberSettings
          break
        case 'service':
          service.value = response.data as ServiceSettings
          break
        case 'order':
          order.value = response.data as OrderSettings
          break
        case 'ldap':
          ldap.value = response.data as LdapSettings
          break
      }
      
      return response.data
    } catch (err: unknown) {
      const errorMessage = getApiErrorMessage(err, 'Einstellungen konnten nicht gespeichert werden')
      error.value = errorMessage
      console.error(`Error updating ${category} settings:`, err)
      throw err
    } finally {
      loading.value = false
    }
  }

  /**
   * Update general settings
   */
  async function updateGeneral(data: Partial<GeneralSettings>) {
    return updateCategorySettings('general', data as Record<string, unknown>)
  }

  /**
   * Update email settings
   */
  async function updateEmail(data: Partial<EmailSettings>) {
    return updateCategorySettings('email', data as Record<string, unknown>)
  }

  /**
   * Update member settings
   */
  async function updateMember(data: Partial<MemberSettings>) {
    return updateCategorySettings('member', data as Record<string, unknown>)
  }

  /**
   * Update service settings
   */
  async function updateService(data: Partial<ServiceSettings>) {
    return updateCategorySettings('service', data as Record<string, unknown>)
  }

  /**
   * Update order settings
   */
  async function updateOrder(data: Partial<OrderSettings>) {
    return updateCategorySettings('order', data as Record<string, unknown>)
  }

  /**
   * Update LDAP settings
   */
  async function updateLdap(data: Partial<LdapSettings>) {
    return updateCategorySettings('ldap', data as Record<string, unknown>)
  }

  async function updateOidc(data: Partial<OIDCSettings>) {
    return updateCategorySettings('oidc', data as Record<string, unknown>)
  }

  /**
   * Test LDAP connection
   */
  async function testLdapConnection() {
    try {
      loading.value = true
      error.value = null
      const response = await settingsApi.testLdapConnection()
      return response.data
    } catch (err: unknown) {
      const errorMessage = getApiErrorMessage(err, 'LDAP-Verbindung konnte nicht geprüft werden')
      error.value = errorMessage
      throw err
    } finally {
      loading.value = false
    }
  }

  /**
   * Browse LDAP directory at a given DN
   */
  async function browseLdapDn(params: LdapBrowseRequest): Promise<LdapBrowseResult> {
    const response = await settingsApi.browseLdap(params)
    return response.data
  }

  /**
   * Fetch LDAP → Department role mappings
   */
  async function fetchDepartmentMappings() {
    try {
      const response = await settingsApi.listDepartmentMappings()
      departmentMappings.value = response.data
    } catch (err: unknown) {
      const errorMessage = getApiErrorMessage(err, 'Abteilungszuordnungen konnten nicht geladen werden')
      error.value = errorMessage
      throw err
    }
  }

  /**
   * Create a new LDAP → Department role mapping
   */
  async function createDepartmentMapping(data: LdapDepartmentRoleMappingCreate) {
    const response = await settingsApi.createDepartmentMapping(data)
    departmentMappings.value.push(response.data)
    return response.data
  }

  /**
   * Delete a LDAP → Department role mapping
   */
  async function deleteDepartmentMapping(id: number) {
    await settingsApi.deleteDepartmentMapping(id)
    departmentMappings.value = departmentMappings.value.filter((m) => m.id !== id)
  }

  /**
   * Clear error state
   */
  function clearError() {
    error.value = null
  }

  /**
   * Reset store to initial state
   */
  function $reset() {
    general.value = null
    email.value = null
    member.value = null
    service.value = null
    order.value = null
    ldap.value = null
    oidc.value = null
    permissions.value = null
    departmentMappings.value = []
    loading.value = false
    error.value = null
  }

  // ============================================================================
  // Return
  // ============================================================================

  return {
    // State
    general,
    email,
    member,
    service,
    order,
    ldap,
    oidc,
    permissions,
    departmentMappings,
    loading,
    error,
    
    // Computed
    hasPermissions,
    hasSettingsRight,
    canViewAnySettings,
    canChangeAnySettings,
    canViewCategory,
    canChangeCategory,
    availableTabs,
    accessTabs,
    navGroups,
    equipmentManagerEmail,
    
    // Actions
    fetchPermissions,
    fetchAllSettings,
    fetchCategorySettings,
    updateCategorySettings,
    updateGeneral,
    updateEmail,
    updateMember,
    updateService,
    updateOrder,
    updateLdap,
    updateOidc,
    testLdapConnection,
    browseLdapDn,
    fetchDepartmentMappings,
    createDepartmentMapping,
    deleteDepartmentMapping,
    clearError,
    $reset
  }
})
