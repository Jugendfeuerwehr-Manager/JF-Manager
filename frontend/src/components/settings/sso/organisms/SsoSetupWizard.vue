<!-- Leads through the SSO setup at the provider and in JF-Manager. -->
<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from 'vue'
import Button from 'primevue/button'
import Message from 'primevue/message'
import PageSection from '@/components/layout/PageSection.vue'
import StateView from '@/components/common/StateView.vue'
import { useSettingsStore } from '@/stores/settings'
import { useSsoSetupStore } from '@/stores/ssoSetup'
import type { TrialReport } from '@/types/oidc'
import CopyField from '../atoms/CopyField.vue'
import ClaimsReport from '../molecules/ClaimsReport.vue'
import GuideSections from '../molecules/GuideSections.vue'
import TrialLogin from '../molecules/TrialLogin.vue'
import { guessProvider, PROVIDER_GUIDES, type ProviderKey } from '../providerGuides'
import OidcGroupMappings from './OidcGroupMappings.vue'
import SsoActivationStep from './SsoActivationStep.vue'
import SsoConnectionStep from './SsoConnectionStep.vue'
import SsoFactorStep from './SsoFactorStep.vue'

const store = useSsoSetupStore()
const settingsStore = useSettingsStore()
const canEdit = computed(() => settingsStore.canChangeCategory('oidc'))

const STEPS = ['Anmeldedienst', 'Dort anlegen', 'Verbindung', 'Probeanmeldung', 'Gruppen', 'Zweiter Faktor', 'Aktivieren']
const step = ref(0)
const loading = ref(true)
const provider = ref<ProviderKey | null>(null)
const heading = ref<HTMLElement | null>(null)
const guide = computed(() => PROVIDER_GUIDES[provider.value ?? 'generic'])

/** Highest step that may be opened; a running setup can be reviewed freely. */
const reachable = computed(() => {
  if (!provider.value) return 0
  if (store.settings?.enabled) return STEPS.length - 1
  if (!store.connectionStored) return 2
  return store.trialPassed ? STEPS.length - 1 : 3
})
const nextHint = computed(() => {
  if (step.value < reachable.value) return ''
  if (step.value === 2) return 'Erst die Verbindung prüfen und speichern.'
  if (step.value === 3) return 'Weiter geht es nach einer erfolgreichen Probeanmeldung.'
  return ''
})
const groups = computed(() => store.trialReport?.groups ?? [])
const knownGroups = computed(() =>
  [store.settings?.admin_group, store.settings?.staff_group].filter((group): group is string => !!group),
)

async function go(target: number) {
  if (target < 0 || target > reachable.value) return
  step.value = target
  await nextTick()
  heading.value?.focus()
}

function takeReport(report: TrialReport) {
  store.report = report
}

onMounted(async () => {
  store.reset()
  await store.load()
  provider.value = guessProvider(store.settings?.issuer_url ?? '')
  loading.value = false
})
</script>

<template>
  <PageSection title="SSO einrichten" description="Schritt für Schritt beim Anmeldedienst und in JF-Manager. Bis zum letzten Schritt ändert sich für eure Leute nichts.">
    <template #actions>
      <router-link to="/settings/oidc" class="link">Zu den Einstellungen</router-link>
    </template>
    <StateView v-if="loading" kind="loading" title="Einstellungen werden geladen …" />
    <StateView v-else-if="!store.settings" kind="error" title="Einstellungen konnten nicht geladen werden" :message="store.error ?? ''" @retry="store.load()" />
    <StateView v-else-if="!canEdit" kind="forbidden" message="Du darfst die SSO-Einstellungen nicht ändern." />
    <template v-else>
      <Message v-if="store.settings.enabled" severity="warn" :closable="false">
        SSO ist bereits eingeschaltet. Änderungen an der Verbindung wirken sofort für alle.
      </Message>
      <nav aria-label="Schritte der Einrichtung">
        <ol class="steps">
          <li v-for="(name, index) in STEPS" :key="name">
            <button type="button" :disabled="index > reachable" :aria-current="index === step ? 'step' : undefined" @click="go(index)">
              {{ index + 1 }}. {{ name }}
            </button>
          </li>
        </ol>
      </nav>

      <article class="step">
        <h3 ref="heading" tabindex="-1">Schritt {{ step + 1 }} von {{ STEPS.length }}: {{ STEPS[step] }}</h3>

        <fieldset v-if="step === 0" class="providers">
          <legend>Welchen Anmeldedienst nutzt ihr?</legend>
          <label v-for="item in PROVIDER_GUIDES" :key="item.key" :class="{ selected: provider === item.key }">
            <input v-model="provider" type="radio" name="sso-provider" :value="item.key" />
            <span><strong>{{ item.name }}</strong><small>{{ item.summary }}</small></span>
          </label>
        </fieldset>

        <template v-else-if="step === 1">
          <Message v-if="guide.note" severity="secondary" :closable="false">{{ guide.note }}</Message>
          <p>Diese beiden Adressen trägst du bei {{ guide.name }} ein. Der Schrägstrich am Ende gehört dazu.</p>
          <CopyField id="sso_callback" label="Rücksprungadresse" :value="store.settings.callback_url ?? ''" />
          <CopyField id="sso_logout" label="Abmeldeadresse" :value="store.settings.backchannel_logout_url ?? ''" />
          <GuideSections :sections="guide.sections" id-prefix="sso_guide" />
        </template>

        <SsoConnectionStep v-else-if="step === 2" :key="guide.key" :guide="guide" @saved="go(3)" />

        <template v-else-if="step === 3">
          <p>
            Melde dich einmal mit einem Konto des Anmeldedienstes an. JF-Manager legt dabei
            <strong>kein Konto an und ändert keine Rollen</strong>, sondern zeigt nur, was passieren würde. Du bleibst hier angemeldet.
          </p>
          <p class="muted">Am besten mit einem Konto, das in den Gruppen für JF-Manager ist.</p>
          <TrialLogin :label="store.report ? 'Erneut probieren' : 'Probeanmeldung starten'" @start="store.report = null" @report="takeReport" />
          <ClaimsReport v-if="store.report" :report="store.report" :guide="guide" />
        </template>

        <template v-else-if="step === 4">
          <p>Lege fest, welche Gruppe welche Abteilung und Rollen bekommt. Ohne Zuordnung können sich Leute anmelden, sehen aber fast nichts.</p>
          <OidcGroupMappings :can-edit="canEdit" :groups="groups" :known-groups="knownGroups" />
        </template>

        <SsoFactorStep v-else-if="step === 5" :guide="guide" />
        <SsoActivationStep v-else-if="step === 6" @go="go" />
      </article>

      <Message v-if="store.error" severity="error" :closable="false">{{ store.error }}</Message>
      <div class="actions">
        <Button type="button" label="Zurück" severity="secondary" outlined :disabled="step === 0" @click="go(step - 1)" />
        <Button v-if="step < STEPS.length - 1" type="button" label="Weiter" :disabled="step >= reachable" :aria-describedby="nextHint ? 'sso-next-hint' : undefined" @click="go(step + 1)" />
        <small v-if="nextHint" id="sso-next-hint">{{ nextHint }}</small>
      </div>
    </template>
  </PageSection>
</template>

<style scoped>
.steps { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); margin: 0; padding: 0; list-style: none; }
.steps button {
  min-height: 44px;
  padding: .5rem .8rem;
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-md);
  background: var(--p-form-field-background);
  color: var(--jf-color-text);
  font: inherit;
  cursor: pointer;
}
.steps button:disabled { color: var(--jf-color-text-muted); cursor: not-allowed; opacity: .7; }
.steps button[aria-current] {
  border-color: var(--jf-color-primary);
  background: var(--jf-color-selected);
  color: var(--jf-color-selected-text);
  font-weight: var(--jf-weight-semibold);
}
.steps button:focus-visible, h3:focus-visible { outline: var(--jf-focus-ring); }
.step { display: flex; flex-direction: column; gap: var(--jf-space-2); min-width: 0; }
.step h3 { margin: 0; font-size: var(--jf-text-lg); }
.step p { margin: 0; }
.providers { display: grid; grid-template-columns: repeat(auto-fit, minmax(14rem, 1fr)); gap: var(--jf-space-1-5); margin: 0; padding: 0; border: 0; }
.providers legend { margin-bottom: var(--jf-space-1); }
.providers label { display: flex; gap: var(--jf-space-1); align-items: flex-start; min-height: 44px; padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); cursor: pointer; }
.providers label.selected { border-color: var(--jf-color-primary); background: var(--jf-color-selected); color: var(--jf-color-selected-text); }
.providers span { display: flex; flex-direction: column; }
.actions { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1-5); }
.actions :deep(.p-button) { min-height: 44px; }
.link { display: inline-flex; align-items: center; min-height: 44px; }
.muted, small { color: var(--jf-color-text-muted); }
</style>
