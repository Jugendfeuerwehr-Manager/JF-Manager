<!-- Addresses the identity provider needs; computed by the backend. -->
<script setup lang="ts">
import { computed, ref } from 'vue'
import Button from 'primevue/button'

const props = defineProps<{ callbackUrl: string; logoutUrl: string }>()

const addresses = computed(() => [
  { id: 'oidc_callback_url', label: 'Rücksprungadresse (Redirect URI)', value: props.callbackUrl, hint: 'Für die Anmeldung nötig.' },
  {
    id: 'oidc_logout_url',
    label: 'Abmeldeadresse (Back-Channel-Logout)',
    value: props.logoutUrl,
    hint: 'Empfohlen: Wer beim Anmeldedienst abgemeldet wird, ist damit auch in JF-Manager abgemeldet.',
  },
])
const status = ref('')

async function copy(label: string, value: string) {
  try {
    await navigator.clipboard.writeText(value)
    status.value = `${label} kopiert.`
  } catch {
    status.value = 'Kopieren nicht möglich. Bitte die Adresse markieren und von Hand kopieren.'
  }
}
</script>

<template>
  <section class="oidc-addresses" aria-labelledby="oidc-addresses-title">
    <h3 id="oidc-addresses-title">Beim Anmeldedienst eintragen</h3>
    <div v-for="item in addresses" :key="item.id" class="address">
      <label :for="item.id">{{ item.label }}</label>
      <div class="address-row">
        <input :id="item.id" :value="item.value" type="text" readonly :aria-describedby="`${item.id}_hint`" />
        <Button type="button" icon="pi pi-copy" severity="secondary" outlined :aria-label="`${item.label} kopieren`" @click="copy(item.label, item.value)" />
      </div>
      <small :id="`${item.id}_hint`">{{ item.hint }}</small>
    </div>
    <p class="address-status" role="status">{{ status }}</p>
  </section>
</template>

<style scoped>
.oidc-addresses { margin-bottom: 1.5rem; }
.oidc-addresses h3 { margin: 0 0 .75rem; font-size: 1rem; }
.address { display: flex; flex-direction: column; gap: .25rem; margin-bottom: .75rem; }
.address label { font-weight: 600; }
.address small { color: var(--p-text-muted-color); }
.address-row { display: flex; gap: .5rem; }
.address-row input {
  flex: 1;
  min-width: 0;
  min-height: 44px;
  padding: .5rem .75rem;
  border: 1px solid var(--p-form-field-border-color);
  border-radius: 6px;
  background: var(--p-form-field-background);
  color: var(--p-form-field-color);
  font: inherit;
}
.address-row :deep(.p-button) { min-width: 44px; min-height: 44px; }
.address-status { min-height: 1.25rem; margin: 0; font-size: .875rem; }
</style>
