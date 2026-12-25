<!-- Button and waiting state of a trial login. -->
<script setup lang="ts">
import Button from 'primevue/button'
import Message from 'primevue/message'
import { popupUnsupported } from '@/composables/useProviderStepUp'
import { useTrialLogin } from '@/composables/useTrialLogin'
import type { FactorSettings, TrialReport } from '@/types/oidc'

const props = defineProps<{ label: string; factor?: FactorSettings; disabled?: boolean }>()
const emit = defineEmits<{ start: []; report: [report: TrialReport] }>()

const { state, start, cancel } = useTrialLogin((report) => emit('report', report))
const unsupported = popupUnsupported()

function begin() {
  emit('start')
  void start(props.factor)
}
</script>

<template>
  <div class="trial">
    <Message v-if="unsupported" severity="warn" :closable="false">
      In der installierten App ist das nicht möglich. Öffne JF-Manager dafür im Browser.
    </Message>
    <template v-else>
      <Button type="button" :label="label" icon="pi pi-external-link" :loading="state.busy" :disabled="disabled || state.waiting" @click="begin" />
      <div v-if="state.waiting" class="trial__waiting" role="status">
        <p>{{ state.blocked ? 'Der Browser hat das neue Fenster blockiert.' : 'Melde dich im neuen Fenster an.' }}</p>
        <p>
          <a :href="state.url" target="_blank">{{ state.blocked ? 'Anmeldefenster öffnen' : 'Kein Fenster zu sehen? Hier öffnen' }}</a>
        </p>
        <p class="trial__hint">
          Zeigt der Anmeldedienst dort eine Fehlermeldung und kommst du nicht zurück, stimmt meist die
          Rücksprungadresse oder die Client ID nicht.
        </p>
        <Button type="button" label="Abbrechen" severity="secondary" text @click="cancel" />
      </div>
    </template>
    <Message v-if="state.error" severity="error" :closable="false">{{ state.error }}</Message>
  </div>
</template>

<style scoped>
.trial { display: flex; flex-direction: column; align-items: flex-start; gap: var(--jf-space-1-5); }
.trial :deep(.p-button) { min-height: 44px; }
.trial__waiting p { margin: 0 0 var(--jf-space-1); }
.trial__waiting a { display: inline-flex; align-items: center; min-height: 44px; }
.trial__hint { font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
</style>
