<template>
  <SettingsCategoryCard
    title="OIDC / SSO Einstellungen"
    description="Anmeldung mit dem Konto eures Anmeldedienstes (OpenID Connect)"
    icon="pi pi-sign-in"
  >
    <div class="setup-entry">
      <p>
        Der Assistent führt durch die Einrichtung bei Keycloak, authentik, Nextcloud und anderen Diensten und
        prüft alles, bevor sich für eure Leute etwas ändert.
      </p>
      <router-link v-if="canEdit" to="/settings/oidc/setup" class="setup-entry__link">
        <i class="pi pi-compass" aria-hidden="true"></i>
        {{ formData.enabled ? 'Einrichtung prüfen oder ändern' : 'Einrichtung starten' }}
      </router-link>
    </div>

    <OidcAddresses :callback-url="redirectUri" :logout-url="logoutUri" />

    <form @submit.prevent="handleSubmit">
      <SettingsCheckbox
        v-model="formData.enabled"
        label="OIDC / SSO aktivieren"
        field-id="oidc_enabled"
        help-text="Wenn aktiviert, erscheint ein SSO-Button auf der Login-Seite"
        :disabled="!canEdit"
      />

      <SettingsTextField
        v-model="formData.provider_name"
        label="Provider Name"
        field-id="oidc_provider_name"
        placeholder="SSO"
        help-text='Anzeigename auf dem Login-Button, z. B. "Nextcloud" oder "Keycloak"'
        :disabled="!canEdit"
      />

      <div class="grid">
        <div class="col-12 md:col-9">
          <SettingsTextField
            v-model="formData.issuer_url"
            label="Issuer URL"
            field-id="oidc_issuer_url"
            placeholder="https://nextcloud.example.org"
            :disabled="!canEdit"
          />
        </div>
        <div class="col-12 md:col-3 flex align-items-end pb-2">
          <Button
            label="Testen"
            icon="pi pi-search"
            severity="info"
            outlined
            :loading="testingDiscovery"
            :disabled="!formData.issuer_url"
            @click.prevent="handleTestDiscovery"
          />
        </div>
      </div>

      <div v-if="discoveryResult" class="mb-3">
        <Message :severity="discoveryResult.ok ? 'success' : 'error'" :closable="true" @close="discoveryResult = null">
          <template v-if="discoveryResult.ok">
            Discovery erfolgreich. Issuer: <code>{{ discoveryResult.issuer }}</code>
          </template>
          <template v-else>
            {{ discoveryResult.detail || 'Discovery fehlgeschlagen.' }}
          </template>
        </Message>
        <div v-if="discoveryResult.ok" class="mt-2 text-sm text-color-secondary">
          <div v-if="discoveryResult.authorization_endpoint">Authorization: {{ discoveryResult.authorization_endpoint }}</div>
          <div v-if="discoveryResult.token_endpoint">Token: {{ discoveryResult.token_endpoint }}</div>
          <div v-if="discoveryResult.userinfo_endpoint">UserInfo: {{ discoveryResult.userinfo_endpoint }}</div>
          <div v-if="discoveryResult.scopes_supported?.length">
            Scopes: {{ discoveryResult.scopes_supported.join(', ') }}
          </div>
        </div>
      </div>

      <SettingsTextField
        v-model="formData.client_id"
        label="Client ID"
        field-id="oidc_client_id"
        placeholder="jf-manager"
        :disabled="!canEdit"
      />

      <div class="field">
        <label for="oidc_client_secret" class="block mb-2">
          Client Secret
          <Tag v-if="formData.has_client_secret" value="gespeichert" severity="success" class="ml-2" />
        </label>
        <Password
          id="oidc_client_secret"
          v-model="formData.client_secret"
          toggleMask
          :feedback="false"
          class="w-full"
          inputClass="w-full"
          :disabled="!canEdit"
          :placeholder="formData.has_client_secret ? '(unverändert lassen wenn kein neues Secret)' : 'Client Secret eingeben'"
        />
      </div>

      <SettingsTextField
        v-model="formData.scope"
        label="Scopes"
        field-id="oidc_scope"
        placeholder="openid email profile"
        help-text="Leerzeichen-getrennte OIDC Scopes"
        :disabled="!canEdit"
      />

      <SettingsTextField
        v-model="formData.groups_claim"
        label="Groups Claim"
        field-id="oidc_groups_claim"
        placeholder="groups"
        help-text="Name des Claims im ID-Token der die Gruppen-Liste enthält"
        :disabled="!canEdit"
      />

      <div class="grid">
        <div class="col-12 md:col-6">
          <SettingsTextField
            v-model="formData.staff_group"
            label="Staff-Gruppe"
            field-id="oidc_staff_group"
            placeholder=""
            help-text="Benutzer in dieser Gruppe erhalten Staff-Rechte"
            :disabled="!canEdit"
          />
        </div>
        <div class="col-12 md:col-6">
          <SettingsTextField
            v-model="formData.admin_group"
            label="Admin-Gruppe"
            field-id="oidc_admin_group"
            placeholder=""
            help-text="Benutzer in dieser Gruppe erhalten Superuser-Rechte"
            :disabled="!canEdit"
          />
        </div>
      </div>

      <SettingsCheckbox
        v-model="formData.require_group_mapping"
        label="Gruppen-Mapping voraussetzen"
        field-id="oidc_require_group_mapping"
        help-text="Login nur erlaubt wenn mindestens ein Abteilungsrollen-Mapping greift"
        :disabled="!canEdit"
      />

      <SettingsCheckbox
        v-model="formData.hide_local_login"
        label="Lokalen Login ausblenden"
        field-id="oidc_hide_local_login"
        help-text="Benutzername/Passwort-Formular standardmäßig auf der Login-Seite verstecken"
        :disabled="!canEdit"
      />

      <p v-if="formData.enabled" class="factor-summary">
        <strong>Zweiter Faktor:</strong> {{ factorSummary }}
        <router-link v-if="canEdit" to="/settings/oidc/setup">Im Assistenten ändern</router-link>
      </p>

      <div class="flex justify-content-end gap-2 mt-3">
        <Button label="Abbrechen" severity="secondary" @click="handleCancel" :disabled="!hasChanges" />
        <Button label="Speichern" type="submit" :loading="saving" :disabled="!canEdit || !hasChanges" />
      </div>
    </form>

    <template v-if="successMessage || errorMessage" #footer>
      <Message v-if="successMessage" severity="success" :closable="false">{{ successMessage }}</Message>
      <Message v-if="errorMessage" severity="error" :closable="true" @close="errorMessage = ''">
        {{ errorMessage }}
      </Message>
    </template>
  </SettingsCategoryCard>

  <!-- Group Mappings -->
  <SettingsCategoryCard
    title="Gruppen-Mapping"
    description="OIDC Gruppen automatisch auf JF-Manager Abteilungen und Rollen abbilden"
    icon="pi pi-users"
    class="mt-4"
  >
    <OidcGroupMappings :can-edit="canEdit" />
  </SettingsCategoryCard>

</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import Button from 'primevue/button'
import Message from 'primevue/message'
import Password from 'primevue/password'
import Tag from 'primevue/tag'
import SettingsCategoryCard from '../atoms/SettingsCategoryCard.vue'
import SettingsTextField from '../atoms/SettingsTextField.vue'
import OidcAddresses from './OidcAddresses.vue'
import SettingsCheckbox from '../atoms/SettingsCheckbox.vue'
import { oidcApi } from '@/api/oidc'
import OidcGroupMappings from '../sso/organisms/OidcGroupMappings.vue'
import type { MfaMode, OIDCSettings, OIDCDiscoveryResult } from '@/types/oidc'

interface Props {
  settings: OIDCSettings | null
  canEdit: boolean
  saving?: boolean
}

interface Emits {
  (e: 'save', data: Partial<OIDCSettings>): void
}

const props = withDefaults(defineProps<Props>(), {
  saving: false,
})

const emit = defineEmits<Emits>()

// Redirect URI shown in the help text — taken from backend so it's correct in
// container/reverse-proxy setups where frontend and backend have different origins.
const redirectUri = computed(
  () => props.settings?.callback_url ?? `${window.location.origin}/api/v1/auth/oidc/callback/`,
)
const logoutUri = computed(
  () => props.settings?.backchannel_logout_url ?? `${window.location.origin}/api/v1/auth/oidc/backchannel-logout/`,
)

const FACTOR_SUMMARY: Record<MfaMode, string> = {
  local: 'JF-Manager prüft ihn.',
  provider_acr: 'Der Anmeldedienst prüft ihn (Stufen, acr).',
  provider_amr: 'Der Anmeldedienst prüft ihn (Verfahren, amr).',
}
const factorSummary = computed(() =>
  formData.mfa_mode !== 'local' && !formData.mfa_delegation_allowed
    ? 'JF-Manager prüft ihn, weil die Abgabe an den Anmeldedienst auf dem Server nicht freigeschaltet ist.'
    : FACTOR_SUMMARY[formData.mfa_mode],
)

const successMessage = ref('')
const errorMessage = ref('')
const testingDiscovery = ref(false)
const discoveryResult = ref<OIDCDiscoveryResult | null>(null)

const formData = reactive<OIDCSettings>({
  enabled: false,
  provider_name: 'SSO',
  issuer_url: '',
  client_id: '',
  client_secret: '',
  has_client_secret: false,
  scope: 'openid email profile',
  groups_claim: 'groups',
  staff_group: '',
  admin_group: '',
  require_group_mapping: false,
  hide_local_login: false,
  mfa_mode: 'local',
  step_up_acr: '',
  acr_mappings: [],
  mfa_delegation_allowed: false,
})

const originalData = ref<OIDCSettings | null>(null)

function copySettings(value: OIDCSettings): OIDCSettings {
  return { ...value, acr_mappings: (value.acr_mappings ?? []).map((mapping) => ({ ...mapping })) }
}

const hasChanges = computed(() => {
  if (!originalData.value) return false
  const keys = Object.keys(formData) as (keyof OIDCSettings)[]
  // acr_mappings is a list, so compare by content.
  return keys.some((k) => JSON.stringify(formData[k]) !== JSON.stringify((originalData.value as OIDCSettings)[k]))
})

watch(
  () => props.settings,
  (val) => {
    if (val) {
      Object.assign(formData, copySettings(val))
      originalData.value = copySettings(val)
    }
  },
  { immediate: true }
)

function handleCancel() {
  if (originalData.value) {
    Object.assign(formData, copySettings(originalData.value))
  }
}

async function handleSubmit() {
  successMessage.value = ''
  errorMessage.value = ''
  // Don't send client_secret if empty (means "keep existing")
  const payload: Partial<OIDCSettings> = { ...formData }
  if (!payload.client_secret) {
    delete payload.client_secret
  }
  delete payload.has_client_secret
  delete payload.callback_url
  delete payload.backchannel_logout_url
  delete payload.mfa_delegation_allowed
  // The assistant changes these, together with the tests they need.
  delete payload.mfa_mode
  delete payload.step_up_acr
  delete payload.acr_mappings
  emit('save', payload)
}

async function handleTestDiscovery() {
  testingDiscovery.value = true
  discoveryResult.value = null
  try {
    const response = await oidcApi.testDiscovery(formData.issuer_url)
    discoveryResult.value = response.data
  } catch {
    discoveryResult.value = { ok: false, detail: 'Verbindung fehlgeschlagen.' }
  } finally {
    testingDiscovery.value = false
  }
}

</script>

<style scoped>
.setup-entry { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--jf-space-2); padding: var(--jf-space-2); border-radius: var(--jf-radius-lg); background: var(--jf-color-info-surface); }
.setup-entry p { flex: 1 1 20rem; margin: 0; }
.setup-entry__link { display: inline-flex; align-items: center; gap: var(--jf-space-1); min-height: 44px; font-weight: var(--jf-weight-semibold); }
</style>
