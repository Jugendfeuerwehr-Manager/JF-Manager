<template>
  <fieldset class="mfa-fields">
    <legend>Zweiter Faktor für SSO-Konten</legend>
    <Message v-if="!allowed" severity="info" :closable="false">
      JF-Manager prüft den zweiten Faktor selbst. Soll das der Anmeldedienst übernehmen, muss der
      Betrieb es zuerst auf dem Server freischalten:
      <code>jfctl config set OIDC_ALLOW_MFA_DELEGATION true</code>, danach <code>jfctl restart</code>.
    </Message>
    <Message v-if="!allowed && mode !== 'local'" severity="warn" :closable="false">
      Hier ist noch der Anmeldedienst eingestellt. Ohne Freischaltung wirkt das nicht; SSO-Konten
      brauchen einen eigenen zweiten Faktor in JF-Manager.
    </Message>

    <div class="field">
      <label for="oidc_mfa_mode">Wer prüft den zweiten Faktor?</label>
      <select
        id="oidc_mfa_mode"
        :value="mode"
        :disabled="disabled || (!allowed && mode === 'local')"
        @change="changeMode(($event.target as HTMLSelectElement).value as MfaMode)"
      >
        <option value="local">JF-Manager</option>
        <option value="provider_acr" :disabled="!allowed">Anmeldedienst mit Stufen (acr), z. B. Keycloak</option>
        <option value="provider_amr" :disabled="!allowed">Anmeldedienst mit Verfahren (amr), z. B. authentik</option>
      </select>
      <small>{{ MODE_HINTS[mode] }}</small>
    </div>

    <template v-if="mode === 'provider_acr'">
      <table class="levels">
        <caption>Bedeutung der acr-Werte. Nicht aufgeführte Werte gelten als ein Faktor.</caption>
        <thead>
          <tr><th scope="col">acr-Wert</th><th scope="col">Bedeutung</th><th scope="col"><span class="sr-only">Aktion</span></th></tr>
        </thead>
        <tbody>
          <tr v-for="(mapping, index) in mappings" :key="index">
            <td>
              <InputText
                :model-value="mapping.acr_value"
                :aria-label="`acr-Wert ${index + 1}`"
                :disabled="disabled"
                @update:model-value="(value) => update(index, { acr_value: value ?? '' })"
              />
            </td>
            <td>
              <select
                :value="mapping.level"
                :aria-label="`Bedeutung von acr-Wert ${index + 1}`"
                :disabled="disabled"
                @change="update(index, { level: ($event.target as HTMLSelectElement).value as OIDCAcrMapping['level'] })"
              >
                <option value="aal1">Ein Faktor</option>
                <option value="aal2">Zwei Faktoren</option>
              </select>
            </td>
            <td>
              <Button
                type="button"
                icon="pi pi-trash"
                severity="danger"
                text
                :aria-label="`acr-Wert ${mapping.acr_value || index + 1} entfernen`"
                :disabled="disabled"
                @click="emit('update:mappings', mappings.filter((_, i) => i !== index))"
              />
            </td>
          </tr>
        </tbody>
      </table>
      <Button
        type="button"
        label="acr-Wert hinzufügen"
        icon="pi pi-plus"
        severity="secondary"
        text
        :disabled="disabled"
        @click="emit('update:mappings', [...mappings, { acr_value: '', level: 'aal2' }])"
      />
      <div class="field">
        <label for="oidc_step_up_acr">Diesen Wert anfordern, wenn ein zweiter Faktor nötig ist</label>
        <select
          id="oidc_step_up_acr"
          :value="stepUpAcr"
          :disabled="disabled"
          @change="emit('update:stepUpAcr', ($event.target as HTMLSelectElement).value)"
        >
          <option value="">Bitte wählen</option>
          <option v-for="value in twoFactorValues" :key="value" :value="value">{{ value }}</option>
        </select>
      </div>
    </template>
  </fieldset>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import type { MfaMode, OIDCAcrMapping } from '@/types/oidc'

interface Props {
  mode: MfaMode
  stepUpAcr: string
  mappings: OIDCAcrMapping[]
  allowed: boolean
  disabled?: boolean
}

const props = defineProps<Props>()
const emit = defineEmits<{
  'update:mode': [value: MfaMode]
  'update:stepUpAcr': [value: string]
  'update:mappings': [value: OIDCAcrMapping[]]
}>()

const MODE_HINTS: Record<MfaMode, string> = {
  local: 'SSO-Konten richten bei Bedarf einen eigenen zweiten Faktor in JF-Manager ein.',
  provider_acr:
    'JF-Manager fordert die Stufe an und prüft sie im ID-Token. In Keycloak gehört dazu „ACR to LoA Mapping“; für die zweite Stufe „Max Age“ auf 0 setzen.',
  provider_amr:
    'JF-Manager prüft, ob das ID-Token ein Verfahren wie „mfa“ oder „otp“ nennt. In authentik muss der Anmelde-Flow immer nach dem zweiten Faktor fragen („Last validation threshold“ 0).',
}

const twoFactorValues = computed(() =>
  props.mappings.filter((mapping) => mapping.level === 'aal2' && mapping.acr_value).map((mapping) => mapping.acr_value),
)

function changeMode(mode: MfaMode) {
  emit('update:mode', mode)
  if (mode === 'provider_acr' && props.mappings.length === 0) {
    emit('update:mappings', [
      { acr_value: 'aal1', level: 'aal1' },
      { acr_value: 'aal2', level: 'aal2' },
    ])
    emit('update:stepUpAcr', 'aal2')
  }
}

function update(index: number, change: Partial<OIDCAcrMapping>) {
  const previous = props.mappings[index]
  if (!previous) return
  const next = { ...previous, ...change }
  emit('update:mappings', props.mappings.map((mapping, i) => (i === index ? next : mapping)))
  // Keep the requested value in step with the row it refers to.
  if (previous.acr_value !== props.stepUpAcr || !props.stepUpAcr) return
  emit('update:stepUpAcr', next.level === 'aal2' ? next.acr_value : '')
}
</script>

<style scoped>
.mfa-fields {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--jf-space-2);
  margin: var(--jf-space-2) 0;
  padding: var(--jf-space-2);
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-lg);
}
legend,
label,
th {
  font-weight: var(--jf-weight-semibold);
}
.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  width: 100%;
}
select {
  min-height: 44px;
  max-width: 100%;
  padding: 0 0.65rem;
  font: inherit;
  color: var(--p-form-field-color);
  background: var(--p-form-field-background);
  border: 1px solid var(--p-form-field-border-color);
  border-radius: 6px;
}
select:focus-visible {
  outline: var(--jf-focus-ring);
}
small,
caption {
  color: var(--jf-color-text-muted);
}
caption {
  text-align: left;
  font-size: var(--jf-text-xs);
}
.levels {
  width: 100%;
}
.levels th {
  text-align: left;
}
.levels :deep(input) {
  width: 100%;
  min-height: 44px;
}
code {
  overflow-wrap: anywhere;
}
.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
}
</style>
