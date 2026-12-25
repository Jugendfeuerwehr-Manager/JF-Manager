<!-- Who checks the second factor? The provider only after two tested confirmations. -->
<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import Button from 'primevue/button'
import Message from 'primevue/message'
import { useSsoSetupStore } from '@/stores/ssoSetup'
import type { FactorSettings, TrialFactorResult, TrialReport } from '@/types/oidc'
import { trialErrorMessage } from '@/utils/oidcErrors'
import OidcMfaFields from '../../molecules/OidcMfaFields.vue'
import GuideSections from '../molecules/GuideSections.vue'
import TrialLogin from '../molecules/TrialLogin.vue'
import type { ProviderGuide } from '../providerGuides'

const props = defineProps<{ guide: ProviderGuide }>()
const store = useSsoSetupStore()

/** The provider may answer from a login of the last ten seconds (max_age). */
const PAUSE_SECONDS = 12

const factor = reactive<FactorSettings>({
  mfa_mode: store.settings?.mfa_mode ?? 'local',
  step_up_acr: store.settings?.step_up_acr ?? '',
  acr_mappings: (store.settings?.acr_mappings ?? []).map((mapping) => ({ ...mapping })),
})
const snapshot = () => JSON.stringify([factor.mfa_mode, factor.mfa_mode === 'provider_acr' ? [factor.step_up_acr, factor.acr_mappings] : null])
const savedState = ref(snapshot())
const changed = computed(() => snapshot() !== savedState.value)
const delegates = computed(() => factor.mfa_mode !== 'local')
const allowed = computed(() => store.settings?.mfa_delegation_allowed ?? false)

const result = computed<TrialFactorResult | null>(() => (store.factorReport?.ok ? store.factorReport.factor ?? null : null))
const confirmations = computed(() => result.value?.confirmations ?? 0)
const proven = computed(() => !!result.value && confirmations.value >= result.value.required)
const askedEveryTime = ref<boolean | null>(null)
const saved = ref(false)
const pause = ref(0)
let timer: number | undefined

const PROBLEMS: Record<TrialFactorResult['problem'], string> = {
  '': '',
  no_auth_time: 'Der Anmeldedienst nennt den Zeitpunkt der Anmeldung nicht (auth_time). Ohne ihn kann er den zweiten Faktor nicht nachweisen.',
  no_second_factor: 'Der Anmeldedienst hat keinen zweiten Faktor bestätigt. Hat das Konto dort einen, und sind Stufen oder Verfahren richtig eingestellt?',
  not_fresh: 'Der Anmeldedienst hat aus einer alten Sitzung geantwortet, ohne neu zu fragen.',
  same_authentication: 'Der Anmeldedienst hat noch aus der Anmeldung von eben geantwortet, das zählt nicht. Warte kurz und prüfe dann noch einmal.',
}
// Values the provider does not announce are most likely misspelled or not set up.
const unknownLevel = computed(() => {
  const known = store.discovery?.acr_values_supported ?? []
  return factor.mfa_mode === 'provider_acr' && known.length > 0 && !!factor.step_up_acr && !known.includes(factor.step_up_acr)
})

function startPause() {
  window.clearInterval(timer)
  pause.value = PAUSE_SECONDS
  timer = window.setInterval(() => {
    pause.value -= 1
    if (pause.value <= 0) window.clearInterval(timer)
  }, 1000)
}

function takeReport(report: TrialReport) {
  store.factorReport = report
  askedEveryTime.value = null
  const factorResult = report.ok ? report.factor : undefined
  if (!factorResult || factorResult.confirmations >= factorResult.required) return
  if (factorResult.confirmations > 0 || factorResult.problem === 'same_authentication') startPause()
}

function remembered() {
  askedEveryTime.value = false
  store.factorReport = null
}

async function save() {
  if (!(await store.saveFactor({ ...factor }))) return
  savedState.value = snapshot()
  saved.value = true
  store.factorReport = null
}

// A result only counts for the settings it was made with.
watch(snapshot, () => {
  store.factorReport = null
  askedEveryTime.value = null
  saved.value = false
})
onBeforeUnmount(() => window.clearInterval(timer))
</script>

<template>
  <div class="factor">
    <p>
      Welche Konten einen zweiten Faktor brauchen, entscheidet immer JF-Manager. Prüfen kann ihn JF-Manager selbst
      oder euer Anmeldedienst. Im Zweifel bleibt es bei JF-Manager.
    </p>
    <Message v-if="!guide.factorMode" severity="info" :closable="false">
      {{ guide.name }} kann den zweiten Faktor nicht nachweisen. JF-Manager prüft ihn selbst.
    </Message>
    <OidcMfaFields
      v-if="guide.factorMode || delegates"
      v-model:mode="factor.mfa_mode"
      v-model:step-up-acr="factor.step_up_acr"
      v-model:mappings="factor.acr_mappings"
      :allowed="allowed"
    />
    <Message v-if="unknownLevel" severity="warn" :closable="false">
      Der Anmeldedienst nennt den acr-Wert „{{ factor.step_up_acr }}“ nicht. Er meldet: {{ store.discovery?.acr_values_supported?.join(', ') }}
    </Message>

    <Button v-if="!delegates && changed" type="button" label="JF-Manager prüfen lassen" icon="pi pi-save" :loading="store.saving" @click="save" />

    <template v-if="delegates && changed && allowed">
      <GuideSections :sections="guide.factorSections" id-prefix="sso_factor_guide" />
      <section class="test" aria-labelledby="factor-test-title">
        <h4 id="factor-test-title">Zweimal prüfen</h4>
        <p>
          Melde dich zweimal nacheinander mit demselben Konto an, das beim Anmeldedienst einen zweiten Faktor hat.
          Achte darauf, ob er <strong>beide Male</strong> nach dem Code fragt.
        </p>
        <TrialLogin
          v-if="!proven"
          :label="pause > 0 ? `Nächste Prüfung in ${pause} s` : confirmations ? 'Zweite Prüfung starten' : 'Erste Prüfung starten'"
          :factor="factor"
          :disabled="pause > 0"
          @start="askedEveryTime = null"
          @report="takeReport"
        />
        <div role="status">
          <Message v-if="store.factorReport && !store.factorReport.ok" severity="error" :closable="false">
            {{ trialErrorMessage(store.factorReport.error) }}
          </Message>
          <Message v-else-if="result?.problem" severity="error" :closable="false">{{ PROBLEMS[result.problem] }}</Message>
          <Message v-else-if="result && !proven" severity="success" :closable="false">Erste Prüfung bestanden.</Message>
          <Message v-else-if="proven" severity="success" :closable="false">Beide Prüfungen bestanden.</Message>
        </div>
        <fieldset v-if="proven && askedEveryTime === null">
          <legend>Hat der Anmeldedienst beide Male nach dem Code gefragt?</legend>
          <p>Das kann JF-Manager nicht sehen, es entscheidet aber darüber, ob ein gestohlener Browser genügt.</p>
          <div class="answers">
            <Button type="button" label="Ja, beide Male" @click="askedEveryTime = true" />
            <Button type="button" label="Nein" severity="secondary" outlined @click="remembered" />
          </div>
        </fieldset>
        <Message v-if="askedEveryTime === false" severity="warn" :closable="false">{{ props.guide.factorRemembered }}</Message>
        <Button v-if="proven && askedEveryTime" type="button" label="Anmeldedienst prüfen lassen" icon="pi pi-save" :loading="store.saving" @click="save" />
      </section>
    </template>
    <Message v-if="saved" severity="success" :closable="false">Gespeichert.</Message>
    <p class="muted">
      Wie lange eine Bestätigung gilt und wann der zweite Faktor erneut nötig ist, steht unter
      <router-link to="/settings/security">Sicherheit → Sitzungen</router-link>.
    </p>
  </div>
</template>

<style scoped>
.factor, .test { display: flex; flex-direction: column; align-items: stretch; gap: var(--jf-space-2); }
.factor > :deep(.p-button), .test > :deep(.p-button) { align-self: flex-start; }
.factor :deep(.p-button) { min-height: 44px; }
.factor p { margin: 0; }
h4 { margin: 0; font-size: var(--jf-text-md); }
fieldset:not(.mfa-fields) { margin: 0; padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); }
legend { font-weight: var(--jf-weight-semibold); }
.answers { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); margin-top: var(--jf-space-1); }
.muted { font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
</style>
