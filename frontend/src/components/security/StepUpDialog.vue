<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import Button from 'primevue/button'
import AppDialog from '@/components/common/AppDialog.vue'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Password from 'primevue/password'
import { setStepUpHandler } from '@/api'
import { popupUnsupported, providerStepUpState } from '@/composables/useProviderStepUp'
import {
  cancelStepUp, confirmStepUp, confirmStepUpAtProvider, confirmStepUpWithPasskey, requestStepUp, stepUpState,
} from '@/composables/useStepUp'
import { useAuthStore } from '@/stores/auth'
import { getApiErrorMessage } from '@/utils/apiError'

const auth = useAuthStore()
const password = ref('')
const code = ref('')
const showRecovery = ref(false)
const redirectOnly = popupUnsupported()
const repeatsFactor = computed(() => stepUpState.reason === 'reverification')
const validity = computed(() => (stepUpState.validMinutes === 1 ? 'eine Minute' : `${stepUpState.validMinutes} Minuten`))

watch(() => stepUpState.visible, visible => {
  if (!visible) {
    // Never keep confirmation secrets in memory longer than needed.
    password.value = ''
    code.value = ''
    showRecovery.value = false
  }
})

function onVisibleChange(visible: boolean) {
  if (!visible) cancelStepUp()
}

function submit() {
  if (stepUpState.passkeyAvailable && !stepUpState.needsCode && !showRecovery.value) {
    void confirmStepUpWithPasskey(password.value)
    return
  }
  void confirmStepUp(password.value, code.value)
}

function usePasskey() {
  if (stepUpState.needsPassword && !password.value) {
    stepUpState.error = 'Bitte zuerst das Passwort eingeben.'
    return
  }
  void confirmStepUpWithPasskey(password.value)
}

/** Leaves the page; the dialog stays open until the browser has moved on. */
async function redirectToProvider() {
  stepUpState.busy = true
  stepUpState.error = ''
  try {
    // The address bar is right even while the first navigation is still pending.
    await auth.loginWithOidc(window.location.pathname + window.location.search + window.location.hash, true)
  } catch (err) {
    stepUpState.error = getApiErrorMessage(err, 'Der Anmeldedienst ist nicht erreichbar.')
    stepUpState.busy = false
  }
}

onMounted(() => setStepUpHandler(reason => requestStepUp(auth.user?.auth_source !== 'oidc', reason)))
onUnmounted(() => setStepUpHandler(null))
</script>

<template>
  <AppDialog
    kind="short"
    :visible="stepUpState.visible"
    :header="repeatsFactor ? 'Zweiten Faktor bestätigen' : 'Aktion bestätigen'"
    :style="{ width: 'min(28rem, 92vw)' }"
    @update:visible="onVisibleChange"
  >
    <form v-if="!stepUpState.ssoOnly" class="step-up-form" @submit.prevent="submit">
      <p v-if="repeatsFactor" class="hint">
        Deine letzte Bestätigung mit dem zweiten Faktor liegt länger zurück. Bitte bestätige ihn erneut,
        danach geht es hier weiter.
      </p>
      <p v-else class="hint">
        Diese Aktion erweitert Zugriffe oder gibt viele Personendaten aus. Bitte bestätige sie erneut.
        Die Bestätigung gilt {{ validity }}.
      </p>
      <div v-if="stepUpState.needsPassword" class="field">
        <label for="step-up-password">Passwort</label>
        <Password input-id="step-up-password" v-model="password" :feedback="false" toggle-mask autocomplete="current-password" required autofocus />
      </div>
      <div v-if="stepUpState.needsCode || showRecovery" class="field">
        <label for="step-up-code">{{ stepUpState.needsCode ? 'Code aus der Authenticator-App oder Wiederherstellungscode' : 'Wiederherstellungscode' }}</label>
        <InputText id="step-up-code" v-model="code" autocomplete="one-time-code" required />
      </div>
      <button v-if="stepUpState.codeOptional" type="button" class="text-link" @click="showRecovery = !showRecovery">
        {{ showRecovery ? 'Passkey verwenden' : 'Wiederherstellungscode verwenden' }}
      </button>
      <Message v-if="stepUpState.error" severity="error" role="alert">{{ stepUpState.error }}</Message>
      <div class="actions">
        <Button
          v-if="stepUpState.passkeyAvailable && (stepUpState.needsCode || showRecovery)"
          type="button"
          label="Mit Passkey"
          icon="pi pi-key"
          severity="secondary"
          :disabled="stepUpState.busy"
          @click="usePasskey"
        />
        <Button
          type="submit"
          :label="stepUpState.passkeyAvailable && !stepUpState.needsCode && !showRecovery ? 'Mit Passkey bestätigen' : 'Bestätigen'"
          :icon="stepUpState.passkeyAvailable && !stepUpState.needsCode && !showRecovery ? 'pi pi-key' : 'pi pi-check'"
          :loading="stepUpState.busy"
        />
        <Button type="button" label="Abbrechen" severity="secondary" text :disabled="stepUpState.busy" @click="cancelStepUp" />
      </div>
    </form>
    <div v-else class="step-up-form">
      <p v-if="repeatsFactor" class="hint">
        Deine letzte Bestätigung mit dem zweiten Faktor liegt länger zurück. Bitte bestätige ihn beim Anmeldedienst.
      </p>
      <p v-else class="hint">
        Bitte bestätige diese Aktion beim Anmeldedienst. Die Bestätigung gilt {{ validity }}.
      </p>
      <p v-if="providerStepUpState.waiting" class="hint" role="status">
        <i class="pi pi-spin pi-spinner" aria-hidden="true"></i>
        Warte auf die Bestätigung im anderen Fenster. Danach geht es hier von selbst weiter.
      </p>
      <p v-else-if="!redirectOnly" class="hint">Dafür öffnet sich ein neues Fenster. Deine Eingaben hier bleiben erhalten.</p>
      <Message v-if="stepUpState.error || providerStepUpState.error" severity="error" role="alert">
        {{ stepUpState.error || providerStepUpState.error }}
      </Message>
      <p v-if="redirectOnly || providerStepUpState.offerRedirect" class="hint">
        <template v-if="!redirectOnly">Klappt es mit dem Fenster nicht, geht es auch hier. </template>
        Du verlässt dabei die Seite, nicht gespeicherte Eingaben gehen verloren. Danach wiederholst du die Aktion.
      </p>
      <div class="actions">
        <Button
          v-if="!redirectOnly"
          :label="providerStepUpState.waiting ? 'Fenster erneut öffnen' : 'Beim Anmeldedienst bestätigen'"
          icon="pi pi-external-link"
          :severity="providerStepUpState.waiting ? 'secondary' : undefined"
          :disabled="stepUpState.busy"
          @click="confirmStepUpAtProvider"
        />
        <Button
          v-if="redirectOnly || providerStepUpState.offerRedirect"
          :label="redirectOnly ? 'Beim Anmeldedienst bestätigen' : 'Im selben Fenster fortfahren'"
          icon="pi pi-sign-in"
          :severity="redirectOnly ? undefined : 'secondary'"
          :loading="stepUpState.busy"
          @click="redirectToProvider"
        />
        <Button label="Abbrechen" severity="secondary" text :disabled="stepUpState.busy" @click="cancelStepUp" />
      </div>
    </div>
  </AppDialog>
</template>

<style scoped>
.step-up-form, .field { display: flex; flex-direction: column; gap: .75rem; }
.hint { color: var(--text-color-secondary); margin: 0; }
.field :deep(.p-password), .field :deep(input) { width: 100%; }
.actions { display: flex; flex-wrap: wrap; gap: .75rem; }
.text-link { align-self: flex-start; background: none; border: 0; padding: 0; color: var(--primary-color); cursor: pointer; text-decoration: underline; }
.actions :deep(.p-button) { min-height: 44px; }
</style>
