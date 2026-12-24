<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import Button from 'primevue/button'
import { oidcErrorMessage } from '@/utils/oidcErrors'
import { announceStepUpResult } from '@/utils/stepUpChannel'

const route = useRoute()
const errorCode = computed(() => (typeof route.query.error === 'string' ? route.query.error : ''))

function closeWindow() {
  window.close()
}

onMounted(() => {
  announceStepUpResult(errorCode.value)
  // Browsers may refuse to close the window; then the page below stays.
  closeWindow()
})
</script>

<template>
  <main class="step-up-done">
    <div :role="errorCode ? 'alert' : 'status'">
      <i :class="errorCode ? 'pi pi-times-circle' : 'pi pi-check-circle'" aria-hidden="true"></i>
      <h1>{{ errorCode ? 'Bestätigung fehlgeschlagen' : 'Bestätigt' }}</h1>
      <p v-if="errorCode">{{ oidcErrorMessage(errorCode) }}</p>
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
