<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { storeToRefs } from 'pinia'
import Button from 'primevue/button'
import Message from 'primevue/message'
import { useDevicePushStore } from '@/stores/devicePush'
import { getApiErrorMessage } from '@/utils/apiError'

const push = useDevicePushStore()
const { supported, enabled, subscribed } = storeToRefs(push)
const loading = ref(true)
const busy = ref(false)
const feedback = ref('')
const failed = ref(false)

async function run(action: () => Promise<void>, done: string) {
  busy.value = true
  feedback.value = ''
  failed.value = false
  try {
    await action()
    feedback.value = done
  } catch (error) {
    failed.value = true
    feedback.value = getApiErrorMessage(error, 'Die Aktion konnte nicht abgeschlossen werden.')
  } finally { busy.value = false }
}
const enable = () => run(() => push.enable({ ...push.choice, participation: true }), 'Push ist auf diesem Gerät aktiviert.')
const disable = () => run(push.disable, 'Push ist auf diesem Gerät ausgeschaltet.')

// The card stays hidden when the state cannot be loaded.
onMounted(async () => {
  try { await push.load() } catch { enabled.value = false } finally { loading.value = false }
})
</script>

<template>
  <section v-if="supported && !loading && enabled" class="push-card" aria-labelledby="push-heading">
    <h2 id="push-heading"><i class="pi pi-mobile" aria-hidden="true" /> Push auf diesem Gerät</h2>
    <p>Hinweise zur Teilnahme erscheinen als Push-Mitteilung. Auf dem Sperrbildschirm stehen keine Namen. Die Einstellung gilt nur für dieses Gerät und kommt nach dem Abmelden zurück, sobald du dich wieder anmeldest.</p>
    <Button v-if="!subscribed" label="Push aktivieren" icon="pi pi-bell" :loading="busy" class="touch" @click="enable" />
    <Button v-else label="Push ausschalten" icon="pi pi-bell-slash" severity="secondary" outlined :loading="busy" class="touch" @click="disable" />
    <Message v-if="feedback" :severity="failed ? 'error' : 'success'" :closable="false" role="status">{{ feedback }}</Message>
  </section>
</template>

<style scoped>
.push-card { display: flex; flex-direction: column; gap: .75rem; align-items: flex-start; padding: 14px; border-radius: 14px; background: var(--p-content-background); border: 1px solid var(--p-content-border-color); }
h2 { margin: 0; font-size: 1.1rem; display: flex; align-items: center; gap: .5rem; }
p { margin: 0; line-height: 1.5; color: var(--p-text-muted-color); font-size: .9rem; }
.touch { min-height: 44px; }
</style>
