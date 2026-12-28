<!-- Issuer, client and scopes: check the provider, then save. -->
<script setup lang="ts">
import { computed, reactive } from 'vue'
import Button from 'primevue/button'
import Message from 'primevue/message'
import Password from 'primevue/password'
import { useSsoSetupStore } from '@/stores/ssoSetup'
import SettingsTextField from '../../atoms/SettingsTextField.vue'
import CapabilityCheck from '../molecules/CapabilityCheck.vue'
import type { ProviderGuide } from '../providerGuides'

const props = defineProps<{ guide: ProviderGuide }>()
const emit = defineEmits<{ saved: [] }>()
const store = useSsoSetupStore()

const stored = store.settings
const form = reactive({
  issuer_url: stored?.issuer_url ?? '',
  client_id: stored?.client_id || props.guide.clientId,
  client_secret: '',
  provider_name: stored?.issuer_url ? stored.provider_name : props.guide.key === 'generic' ? 'SSO' : props.guide.name,
  scope: stored?.scope || 'openid email profile',
  groups_claim: stored?.groups_claim || 'groups',
})
const issuer = computed(() => form.issuer_url.trim())
const checked = computed(() => store.discovery !== null && store.checkedIssuer === issuer.value)
const blocked = computed(() => !store.discovery?.ok || !!store.discovery.checks?.some((check) => check.status === 'error'))
const complete = computed(() => !!issuer.value && !!form.client_id.trim() && (!!form.client_secret || !!stored?.has_client_secret))
// The delegation was proven for the old connection; the server refuses to move it.
const delegated = computed(() => store.settings?.mfa_mode !== 'local')

async function save() {
  if (!checked.value) await store.checkProvider(issuer.value)
  if (blocked.value) return
  const saved = await store.saveConnection({
    issuer_url: issuer.value,
    client_id: form.client_id.trim(),
    provider_name: form.provider_name.trim() || 'SSO',
    scope: form.scope.trim(),
    groups_claim: form.groups_claim.trim(),
    // Empty means: keep the stored secret.
    ...(form.client_secret ? { client_secret: form.client_secret.trim() } : {}),
  })
  if (!saved) return
  form.client_secret = ''
  emit('saved')
}
</script>

<template>
  <form class="connection" @submit.prevent="save">
    <Message v-if="delegated" severity="warn" :closable="false">
      Der Anmeldedienst prüft zurzeit den zweiten Faktor. Für eine andere Issuer URL oder Client ID stelle
      das im Schritt „Zweiter Faktor“ zuerst auf JF-Manager zurück.
    </Message>
    <div>
      <SettingsTextField v-model="form.issuer_url" label="Issuer URL" field-id="sso_issuer" :placeholder="guide.issuerExample" :help-text="guide.issuerHint" required />
      <Button type="button" label="Dienst prüfen" icon="pi pi-search" severity="secondary" outlined :loading="store.checking" :disabled="!issuer" @click="store.checkProvider(issuer)" />
    </div>
    <CapabilityCheck v-if="checked && store.discovery" :result="store.discovery" />
    <SettingsTextField v-model="form.client_id" label="Client ID" field-id="sso_client_id" required />
    <div class="field">
      <label for="sso_client_secret">Client Secret</label>
      <Password
        v-model="form.client_secret"
        input-id="sso_client_secret"
        toggle-mask
        :feedback="false"
        autocomplete="off"
        :placeholder="stored?.has_client_secret ? 'gespeichert, leer lassen zum Behalten' : ''"
      />
      <small>Wird verschlüsselt gespeichert und nie wieder angezeigt.</small>
    </div>
    <SettingsTextField v-model="form.provider_name" label="Name auf dem Anmeldeknopf" field-id="sso_provider_name" />
    <details>
      <summary>Weitere Angaben</summary>
      <SettingsTextField v-model="form.scope" label="Scopes" field-id="sso_scope" />
      <SettingsTextField v-model="form.groups_claim" label="Name des Gruppen-Claims" field-id="sso_groups_claim" />
    </details>
    <Button type="submit" label="Prüfen und speichern" icon="pi pi-save" :loading="store.saving || store.checking" :disabled="!complete" />
  </form>
</template>

<style scoped>
.connection { display: flex; flex-direction: column; align-items: stretch; gap: var(--jf-space-2); }
.connection > :deep(.p-button) { align-self: flex-start; }
.connection :deep(.p-button) { min-height: 44px; }
.field { display: flex; flex-direction: column; gap: 6px; }
.field label { font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.field :deep(input) { width: 100%; }
summary { min-height: 44px; display: flex; align-items: center; cursor: pointer; }
small { color: var(--jf-color-text-muted); }
</style>
