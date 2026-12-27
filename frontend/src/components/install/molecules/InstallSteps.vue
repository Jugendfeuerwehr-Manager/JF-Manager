<script setup lang="ts">
import { computed, ref } from 'vue'
import Button from 'primevue/button'
import { afterInstall, detectInstallTarget, installSteps } from '@/utils/installGuide'
import { installApp, installPrompt } from '@/utils/pwa'

const target = detectInstallTarget()
const steps = computed(() => installSteps(target))
const installing = ref(false)

async function install() {
  installing.value = true
  try { await installApp() } finally { installing.value = false }
}
</script>

<template>
  <div class="install-steps">
    <Button v-if="installPrompt" label="App installieren" icon="pi pi-download" class="touch" :loading="installing" @click="install" />
    <ol v-else>
      <li v-for="step in steps" :key="step">{{ step }}</li>
    </ol>
    <p>{{ afterInstall(target.device) }}</p>
  </div>
</template>

<style scoped>
.install-steps { display: flex; flex-direction: column; align-items: flex-start; gap: var(--jf-space-2); }
ol { margin: 0; padding-left: 1.5rem; display: grid; gap: var(--jf-space-1); }
li, p { line-height: 1.5; }
p { margin: 0; color: var(--jf-color-text-muted); }
.touch { min-height: 44px; }
</style>
