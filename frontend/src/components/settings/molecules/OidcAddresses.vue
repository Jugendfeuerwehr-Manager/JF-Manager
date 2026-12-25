<!-- Addresses the identity provider needs; computed by the backend. -->
<script setup lang="ts">
import CopyField from '../sso/atoms/CopyField.vue'

defineProps<{ callbackUrl: string; logoutUrl: string }>()
</script>

<template>
  <section class="oidc-addresses" aria-labelledby="oidc-addresses-title">
    <h3 id="oidc-addresses-title">Beim Anmeldedienst eintragen</h3>
    <CopyField
      id="oidc_callback_url"
      label="Rücksprungadresse (Redirect URI)"
      :value="callbackUrl"
      hint="Für die Anmeldung nötig."
    />
    <CopyField
      id="oidc_logout_url"
      label="Abmeldeadresse (Back-Channel-Logout)"
      :value="logoutUrl"
      hint="Empfohlen: Wer beim Anmeldedienst abgemeldet wird, ist damit auch in JF-Manager abgemeldet."
    />
  </section>
</template>

<style scoped>
.oidc-addresses { display: flex; flex-direction: column; gap: var(--jf-space-1-5); }
.oidc-addresses h3 { margin: 0; font-size: var(--jf-text-md); }
</style>
