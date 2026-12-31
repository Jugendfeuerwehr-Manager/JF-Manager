<script setup lang="ts">
import { ref } from 'vue'
import Button from 'primevue/button'
import { useDevicePushStore } from '@/stores/devicePush'
import { getApiErrorMessage } from '@/utils/apiError'

/** Only when the browser refuses to bring push back without a tap. */
const push = useDevicePushStore()
const busy = ref(false)
const error = ref('')

async function enable() {
  busy.value = true
  error.value = ''
  try { await push.enable() } catch (err) {
    error.value = getApiErrorMessage(err, 'Mitteilungen konnten nicht aktiviert werden.')
  } finally { busy.value = false }
}
</script>

<template>
  <section v-if="push.needsTap" class="push-hint" aria-label="Mitteilungen auf diesem Gerät">
    <p><i class="pi pi-bell-slash" aria-hidden="true" /> Auf diesem Gerät kommen gerade keine Mitteilungen an.</p>
    <p v-if="error" class="error" role="alert"><i class="pi pi-exclamation-triangle" aria-hidden="true" /> {{ error }}</p>
    <div class="actions">
      <Button label="Mitteilungen aktivieren" icon="pi pi-bell" class="touch" :loading="busy" @click="enable" />
      <Button label="Ausgeschaltet lassen" severity="secondary" text class="touch" :disabled="busy" @click="push.decline()" />
    </div>
  </section>
</template>

<style scoped>
.push-hint { display: grid; gap: var(--jf-space-1); margin-bottom: var(--jf-space-2); padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: 14px; background: var(--jf-color-card); color: var(--jf-color-text); }
p { margin: 0; line-height: 1.5; }
.error { color: var(--jf-color-danger); }
.actions { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.touch { min-height: 44px; }
</style>
