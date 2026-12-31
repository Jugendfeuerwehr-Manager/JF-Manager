<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { storeToRefs } from 'pinia'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import Message from 'primevue/message'
import InstallSteps from '@/components/install/molecules/InstallSteps.vue'
import { useDevicePushStore } from '@/stores/devicePush'
import { getApiErrorMessage } from '@/utils/apiError'
import { standalone } from '@/utils/pwa'

const push = useDevicePushStore()
const { supported, enabled, subscribed } = storeToRefs(push)
const choice = reactive({ ...push.choice })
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
const save = () => run(() => push.enable({ ...choice }), 'Push-Mitteilungen sind auf diesem Gerät aktiviert.')
const disable = () => run(push.disable, 'Push-Mitteilungen sind auf diesem Gerät ausgeschaltet.')
const test = () => run(push.sendTest, 'Test-Mitteilung vorgemerkt. Der Versand kann einen Moment dauern.')

onMounted(async () => {
  try {
    await push.load()
    Object.assign(choice, push.choice)
  } catch {
    failed.value = true
    feedback.value = 'Die Geräteeinstellungen konnten nicht geladen werden. Bitte Seite erneut öffnen.'
  } finally { loading.value = false }
})
</script>

<template>
  <section class="device-settings" aria-labelledby="device-heading">
    <h3 id="device-heading"><i class="pi pi-mobile" aria-hidden="true" /> App & Mitteilungen</h3>
    <p>Installiere den JF-Manager für direkten Zugriff vom Startbildschirm.</p>
    <Message v-if="standalone" severity="success" :closable="false">Du verwendest bereits die installierte Web-App.</Message>
    <InstallSteps v-else />
    <p>Mitteilungen informieren dich über neue oder geänderte Dienste sowie neue Bestellungen und Statuswechsel. Auf dem Sperrbildschirm erscheinen keine Mitgliedernamen.</p>
    <Message v-if="!supported" severity="info" :closable="false">Dieser Browser unterstützt hier kein Push. Auf iPhone/iPad öffne die installierte Web-App; die Seite muss über HTTPS erreichbar sein.</Message>
    <Message v-else-if="!loading && !enabled" severity="info" :closable="false">Push wurde auf diesem Server noch nicht eingerichtet. Bitte die Administration ansprechen.</Message>
    <div v-else-if="!loading" class="push-controls">
      <label><Checkbox v-model="choice.services" binary :disabled="busy" /> Dienste</label>
      <label><Checkbox v-model="choice.orders" binary :disabled="busy" /> Bestellungen</label>
      <label><Checkbox v-model="choice.requests" binary :disabled="busy" /> Anträge</label>
      <label><Checkbox v-model="choice.participation" binary :disabled="busy" /> Teilnahme</label>
      <div class="actions">
        <Button :label="subscribed ? 'Auswahl speichern' : 'Mitteilungen aktivieren'" icon="pi pi-bell" :loading="busy" @click="save" />
        <Button v-if="subscribed" label="Test senden" severity="secondary" :disabled="busy" @click="test" />
        <Button v-if="subscribed" label="Ausschalten" severity="secondary" outlined :disabled="busy" @click="disable" />
      </div>
      <p class="hint">Die Auswahl gilt nur für dieses Gerät. Nach dem Abmelden kommen keine Mitteilungen mehr. Meldest du dich mit demselben Konto wieder an, sind sie automatisch wieder aktiv. Für Daten und Änderungen ist eine Internetverbindung erforderlich.</p>
    </div>
    <Message v-if="feedback" :severity="failed ? 'error' : 'success'" :closable="false" role="status">{{ feedback }}</Message>
  </section>
</template>

<style scoped>
.device-settings { display: grid; gap: 1rem; }
h3 { display: flex; align-items: center; gap: .5rem; }
p { line-height: 1.6; }
.hint { color: var(--p-text-muted-color); font-size: .9rem; }
.push-controls { display: grid; gap: 1rem; }
label, .actions { display: flex; align-items: center; gap: .75rem; flex-wrap: wrap; }
</style>
