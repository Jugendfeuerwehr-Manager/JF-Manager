<script setup lang="ts">
/** Last page of a provider window: confirmation (step-up) or trial login. */
import { computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import Button from 'primevue/button'
import { oidcErrorMessage, trialErrorMessage } from '@/utils/oidcErrors'
import { announceStepUpResult, TRIAL_CHANNEL } from '@/utils/stepUpChannel'

const props = defineProps<{ trial?: boolean }>()
const route = useRoute()
const errorCode = computed(() => (typeof route.query.error === 'string' ? route.query.error : ''))
const title = computed(() => {
  if (props.trial) return errorCode.value ? 'Probeanmeldung fehlgeschlagen' : 'Probeanmeldung beendet'
  return errorCode.value ? 'Bestätigung fehlgeschlagen' : 'Bestätigt'
})
const message = computed(() => (props.trial ? trialErrorMessage : oidcErrorMessage)(errorCode.value))

function closeWindow() {
  window.close()
}

onMounted(() => {
  if (props.trial) announceStepUpResult(errorCode.value, TRIAL_CHANNEL)
  else announceStepUpResult(errorCode.value)
  // Browsers may refuse to close the window; then the page below stays.
  closeWindow()
})
</script>

<template>
  <main class="step-up-done">
    <div :role="errorCode ? 'alert' : 'status'">
      <i :class="errorCode ? 'pi pi-times-circle' : 'pi pi-check-circle'" aria-hidden="true"></i>
      <h1>{{ title }}</h1>
      <p v-if="errorCode">{{ message }}</p>
      <p>Du kannst dieses Fenster schließen und im JF-Manager weitermachen.</p>
    </div>
    <Button label="Fenster schließen" severity="secondary" @click="closeWindow" />
  </main>
</template>

<style scoped>
.step-up-done {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 1rem;
  padding: 1.5rem;
  text-align: center;
}
.step-up-done i { font-size: 2.5rem; color: var(--p-primary-color); }
.step-up-done h1 { margin: .75rem 0 0; font-size: 1.5rem; }
.step-up-done p { margin: .5rem 0 0; }
.step-up-done :deep(.p-button) { min-height: 44px; }
</style>
