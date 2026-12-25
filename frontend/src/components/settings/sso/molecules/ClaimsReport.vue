<!-- What a real login of the tested account would lead to. -->
<script setup lang="ts">
import { computed } from 'vue'
import Message from 'primevue/message'
import type { TrialReport } from '@/types/oidc'
import { trialErrorMessage } from '@/utils/oidcErrors'
import type { ProviderGuide } from '../providerGuides'
import StatusLine from '../atoms/StatusLine.vue'

const props = defineProps<{ report: TrialReport; guide: ProviderGuide }>()

const success = computed(() => (props.report.ok ? props.report : null))
const failure = computed(() => (props.report.ok ? null : props.report))
const accountStatus = computed(() => {
  const problem = success.value?.account_problem
  if (!problem) return 'ok'
  return problem === 'no_email' || problem === 'email_unverified' ? 'error' : 'warning'
})
const accountTitle = computed(() => {
  if (success.value?.account === 'existing') return 'Das Konto gibt es schon in JF-Manager'
  if (success.value?.account === 'new') return 'JF-Manager würde ein neues Konto anlegen'
  return 'Dieses Konto käme nicht hinein'
})
const accountHint = computed(() => {
  switch (success.value?.account_problem) {
    case 'no_email':
    case 'email_unverified':
      return props.guide.emailHint
    case 'email_taken':
      return 'Die Verbindung funktioniert trotzdem. Mit einer Adresse, die es in JF-Manager noch nicht gibt, klappt die Anmeldung.'
    case 'no_mapping':
      return 'Lege im nächsten Schritt eine Zuordnung an.'
    default:
      return ''
  }
})
const fullPaths = computed(() => success.value?.groups.some((group) => group.startsWith('/')) ?? false)

function show(value: unknown): string {
  if (Array.isArray(value)) return value.join(', ') || '(leer)'
  if (typeof value === 'boolean') return value ? 'ja' : 'nein'
  return String(value)
}
const values = computed(() => {
  const given = success.value?.values
  if (!given) return []
  return [
    ['E-Mail bestätigt (email_verified)', given.email_verified],
    ['Stufe (acr)', given.acr],
    ['Verfahren (amr)', given.amr],
    ['Zeitpunkt der Anmeldung (auth_time)', typeof given.auth_time === 'number' ? new Date(given.auth_time * 1000).toLocaleString('de-DE') : given.auth_time],
  ].map(([label, value]) => ({ label: String(label), value: value === undefined ? 'nicht geliefert' : show(value) }))
})
</script>

<template>
  <Message v-if="failure" severity="error" :closable="false">
    {{ trialErrorMessage(failure.error) }}
    <template v-if="failure.provider_error"> Meldung des Dienstes: <code>{{ failure.provider_error }}</code></template>
  </Message>
  <div v-else-if="success" class="claims-report">
    <ul aria-label="Ergebnis der Probeanmeldung">
      <StatusLine status="ok" title="Verbindung, Client ID und Secret stimmen" />
      <StatusLine :status="accountStatus" :title="accountTitle">
        <template v-if="success.account_problem" #default>{{ success.account_problem_text }} {{ accountHint }}</template>
      </StatusLine>
      <StatusLine v-if="!success.groups_sent" status="warning" title="Keine Gruppen im ID-Token">
        Der Claim <code>{{ success.groups_claim }}</code> fehlt. {{ guide.groupsHint }}
      </StatusLine>
      <StatusLine v-else-if="fullPaths" status="warning" title="Gruppen mit vollem Pfad">
        Die Gruppennamen beginnen mit „/“. In Keycloak beim Mapper „Full group path“ ausschalten.
      </StatusLine>
      <StatusLine v-else status="ok" title="Gruppen kommen an">
        {{ success.groups.join(', ') || 'Dieses Konto ist in keiner Gruppe.' }}
      </StatusLine>
      <StatusLine v-if="success.superuser" status="warning" title="Dieses Konto würde Superuser">
        Es ist in der Admin-Gruppe und dürfte alles.
      </StatusLine>
    </ul>
    <details>
      <summary>Was der Anmeldedienst geschickt hat</summary>
      <dl>
        <template v-for="item in values" :key="item.label"><dt>{{ item.label }}</dt><dd>{{ item.value }}</dd></template>
        <dt>Alle Angaben (nur Namen)</dt><dd>{{ success.claims.join(', ') }}</dd>
        <dt>Zweiter Faktor in JF-Manager Pflicht</dt><dd>{{ success.second_factor_required ? 'ja' : 'nein' }}</dd>
      </dl>
    </details>
  </div>
</template>

<style scoped>
.claims-report { display: flex; flex-direction: column; gap: var(--jf-space-2); }
ul { display: flex; flex-direction: column; gap: var(--jf-space-1); margin: 0; padding: 0; }
summary { min-height: 44px; display: flex; align-items: center; cursor: pointer; }
dt { font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
dd { margin: 0 0 var(--jf-space-1); overflow-wrap: anywhere; }
</style>
