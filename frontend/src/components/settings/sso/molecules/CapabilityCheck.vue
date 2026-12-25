<!-- What the discovery document says about the provider. -->
<script setup lang="ts">
import { computed } from 'vue'
import Message from 'primevue/message'
import type { OIDCDiscoveryResult, ProviderCheckId } from '@/types/oidc'
import StatusLine from '../atoms/StatusLine.vue'

const props = defineProps<{ result: OIDCDiscoveryResult }>()

/** [title, explanation if it is missing] */
const TEXTS: Record<ProviderCheckId, [string, string]> = {
  issuer: ['Issuer URL stimmt überein', 'Der Dienst nennt sich selbst anders. Trage genau die Adresse ein, die er meldet.'],
  endpoints: ['Adressen liegen beim Dienst', 'Anmelde-, Token- und Schlüsseladresse müssen über HTTPS auf demselben Host liegen wie die Issuer URL.'],
  signature: ['Signatur wird unterstützt', 'JF-Manager braucht asymmetrisch signierte ID-Tokens, z. B. RS256.'],
  pkce: ['PKCE mit S256', 'Der Dienst nennt S256 nicht. JF-Manager schickt PKCE trotzdem mit; die Probeanmeldung zeigt, ob es klappt.'],
  logout: ['Meldet Abmeldungen', 'Ohne Back-Channel-Logout bleibt JF-Manager offen, wenn sich jemand beim Anmeldedienst abmeldet.'],
  levels: ['Stufen (acr) für den zweiten Faktor', 'Nur nötig, wenn der Dienst den zweiten Faktor über Stufen nachweisen soll.'],
  par: ['Geschützte Anfragen (PAR)', 'Nur für den zweiten Faktor empfohlen: Vorgaben laufen dann nicht über den Browser.'],
}
const checks = computed(() => props.result.checks ?? [])
const wrongIssuer = computed(() => checks.value.some((check) => check.id === 'issuer' && check.status !== 'ok'))
</script>

<template>
  <Message v-if="!result.ok" severity="error" :closable="false">
    {{ result.detail || 'Unter dieser Adresse antwortet kein Anmeldedienst.' }}
  </Message>
  <ul v-else class="checks" aria-label="Ergebnis der Prüfung">
    <StatusLine v-for="check in checks" :key="check.id" :status="check.status" :title="TEXTS[check.id][0]">
      <template v-if="check.status !== 'ok'" #default>
        {{ TEXTS[check.id][1] }}
        <template v-if="check.id === 'issuer' && wrongIssuer && result.issuer">
          Er meldet: <code>{{ result.issuer }}</code>
        </template>
      </template>
    </StatusLine>
  </ul>
</template>

<style scoped>
.checks { display: flex; flex-direction: column; gap: var(--jf-space-1); margin: 0; padding: 0; }
code { overflow-wrap: anywhere; }
</style>
