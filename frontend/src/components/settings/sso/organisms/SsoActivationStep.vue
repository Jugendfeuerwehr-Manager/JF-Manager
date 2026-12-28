<!-- Last look before everybody sees the new button on the login page. -->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import Button from 'primevue/button'
import Message from 'primevue/message'
import { useSsoSetupStore } from '@/stores/ssoSetup'
import SettingsCheckbox from '../../atoms/SettingsCheckbox.vue'
import StatusLine, { type LineStatus } from '../atoms/StatusLine.vue'

const emit = defineEmits<{ go: [step: number] }>()
const store = useSsoSetupStore()

interface Item {
  title: string
  status: LineStatus
  text?: string
  /** Step that helps with it. */
  step?: number
}

const enabled = computed(() => store.settings?.enabled ?? false)
const items = computed<Item[]>(() => {
  const mapped = store.mappings.length > 0
  return [
    { title: 'Verbindung geprüft', status: store.connectionUsable ? 'ok' : 'error', text: store.connectionUsable ? '' : 'Den Anmeldedienst erneut prüfen.', step: 2 },
    { title: 'Probeanmeldung erfolgreich', status: store.trialPassed ? 'ok' : 'error', text: store.trialPassed ? '' : 'Es fehlt eine erfolgreiche Probeanmeldung mit dieser Verbindung.', step: 3 },
    {
      title: 'Notzugang vorhanden',
      status: store.status?.emergency_admin ? 'ok' : 'error',
      text: store.status?.emergency_admin
        ? ''
        : 'Fällt der Anmeldedienst aus, kommt ihr nur mit einem lokalen Konto hinein. Nötig ist ein aktiver Superuser mit Passwort und zweitem Faktor in JF-Manager.',
    },
    { title: 'Gruppen zugeordnet', status: mapped ? 'ok' : 'warning', text: mapped ? '' : 'Ohne Zuordnung bekommt niemand über SSO eine Rolle.', step: 4 },
    ...(store.providerMakesSuperusers
      ? [{ title: 'Anmeldedienst vergibt Superuser-Rechte', status: 'warning' as const, text: `Wer dort in der Gruppe „${store.settings?.admin_group}“ ist, darf in JF-Manager alles. Verhindern lässt sich das auf dem Server mit: jfctl config set OIDC_SUPERUSER_FROM_CLAIM false` }]
      : []),
  ]
})
const ready = computed(() => items.value.every((item) => item.status !== 'error'))

const hideLocal = ref(store.settings?.hide_local_login ?? false)

async function changeHideLocal(value: boolean) {
  hideLocal.value = value
  if (!(await store.save({ hide_local_login: value }))) hideLocal.value = !value
}

// The emergency account may have been set up in the meantime.
onMounted(() => { void store.fetchStatus().catch(() => undefined) })
</script>

<template>
  <template v-if="enabled">
    <Message severity="success" :closable="false">SSO ist eingeschaltet. Auf der Anmeldeseite steht jetzt „Mit {{ store.settings?.provider_name }} anmelden“.</Message>
    <p>Melde dich jetzt in einem privaten Browserfenster einmal richtig über SSO an und bleib hier so lange angemeldet.</p>
    <SettingsCheckbox
      :model-value="hideLocal"
      label="Lokalen Login ausblenden"
      field-id="sso_hide_local"
      help-text="Erst einschalten, wenn die Anmeldung über SSO klappt. Über einen kleinen Link bleibt der lokale Login erreichbar."
      :disabled="store.saving"
      @update:model-value="changeHideLocal"
    />
  </template>
  <template v-else>
    <ul class="checklist" aria-label="Vor dem Einschalten">
      <StatusLine v-for="item in items" :key="item.title" :status="item.status" :title="item.title">
        <template v-if="item.text" #default>
          {{ item.text }}
          <Button v-if="item.step !== undefined" type="button" label="Zum Schritt" text size="small" :aria-label="`Zum Schritt für: ${item.title}`" @click="emit('go', item.step)" />
        </template>
      </StatusLine>
    </ul>
    <Button class="activate" type="button" label="SSO einschalten" icon="pi pi-check" :loading="store.saving" :disabled="!ready" @click="store.save({ enabled: true })" />
  </template>
</template>

<style scoped>
.checklist { display: flex; flex-direction: column; gap: var(--jf-space-1-5); margin: 0; padding: 0; }
.checklist :deep(.p-button), .activate { min-height: 44px; }
.activate { align-self: flex-start; }
p { margin: 0; }
</style>
