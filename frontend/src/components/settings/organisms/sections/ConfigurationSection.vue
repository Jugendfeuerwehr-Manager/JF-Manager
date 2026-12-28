<template>
  <section class="configuration-section" :class="{ 'configuration-section--card': !embedded }">
    <p v-if="kind === 'training'">
      Standardwerte für neue Übungen und Bausteine. Bereits geplante Übungen bleiben erhalten.
    </p>
    <p v-if="kind === 'vocabulary'">
      Passe die Modulnamen in der Navigation und die Bezeichnung für Betreuende an deine Organisation an.
    </p>
    <p v-if="kind === 'modules'">
      Schalte nur ein, was deine Organisation braucht. Module mit dem Hinweis „Erprobung“ sind neu, können sich noch
      ändern und sind anfangs aus. Ein ausgeschaltetes Modul verschwindet für alle aus Navigation, Profilen und
      Schnittstelle. Die Daten bleiben erhalten und sind nach dem Einschalten wieder da.
    </p>
    <p v-if="kind === 'login'">
      Texte der öffentlichen Anmeldeseite. Nur reiner Text, Zeilenumbrüche bleiben erhalten; ein
      leeres Feld blendet den Text aus.
    </p>
    <p v-if="kind === 'security'">
      Die nächste Sitzungsprüfung verwendet die neuen Werte, auch für bereits angemeldete Geräte.
      Die maximale Dauer muss mindestens der Zeit ohne Aktivität entsprechen.
    </p>
    <p v-if="kind === 'push'">
      Richte zuerst den Versandschlüssel ein und aktiviere anschließend Push. Jedes Gerät meldet
      sich zusätzlich im persönlichen Profil an.
    </p>
    <p v-if="kind === 'privacy'">
      Nach Ablauf löscht ein nächtlicher Wartungsauftrag die Daten. Kürzere Fristen wirken bei der
      nächsten Ausführung; Sicherungen enthalten gelöschte Daten noch bis zu ihrem eigenen Ablauf.
      Texte von Einträgen, die Eltern sehen, sind immer verschlüsselt; für interne Einträge legt der
      Schalter unten fest, ob sie verschlüsselt oder durchsuchbar gespeichert werden.
    </p>
    <p v-if="loading" role="status">Einstellungen werden geladen …</p>
    <Message v-if="error" severity="error" :closable="false">{{ error }}</Message>
    <Button v-if="error && !category" label="Erneut laden" @click="load" />
    <Message v-if="success" severity="success" :closable="false">{{ success }}</Message>
    <form v-if="category" ref="formElement" @submit.prevent="save">
      <div v-if="kind === 'modules'" class="module-groups">
        <section v-for="group in moduleGroups" :key="group.key" class="module-group" :aria-labelledby="`module-group-${group.key}`">
          <h3 :id="`module-group-${group.key}`">{{ group.label }}</h3>
          <article v-for="m in group.modules" :key="m.name" class="module-card" :class="{ 'is-off': !form[m.name] }">
            <div class="module-card__text">
              <label :for="`config-${m.name}`" class="module-card__name">{{ m.field.label }}<span v-if="m.preview" class="module-card__preview">Erprobung</span></label>
              <p :id="`config-${m.name}-help`" class="module-card__help">{{ m.field.validation }}</p>
              <p v-if="m.places.length" class="module-card__places">
                <span class="module-card__places-label">Erscheint in</span>
                <span v-for="place in m.places" :key="place" class="module-card__place">{{ place }}</span>
              </p>
              <p v-for="note in m.notes" :key="note" class="module-card__note"><i class="pi pi-info-circle" aria-hidden="true"></i> {{ note }}</p>
              <small v-if="m.field.locked">Am Host vorgegeben; hier gesperrt</small>
            </div>
            <ToggleSwitch
              v-model="form[m.name] as boolean"
              :input-id="`config-${m.name}`"
              :aria-describedby="`config-${m.name}-help`"
              :disabled="!category.can_change || m.field.locked || saving"
            />
          </article>
        </section>
      </div>
      <template v-else>
      <div v-for="[name, field] in visibleFields" :key="name" class="configuration-field" :class="{ 'configuration-field--switch': field.type === 'boolean' }">
        <label :for="`config-${name}`">{{
          kind === 'security' ? field.label.replace(' (Sekunden)', '') : field.label
        }}</label>
        <ToggleSwitch
          v-if="field.type === 'boolean'"
          :model-value="Boolean(form[name])"
          :input-id="`config-${name}`"
          :disabled="!category.can_change || field.locked || saving"
          @update:model-value="form[name] = $event"
        />
        <template v-else-if="kind === 'security'">
          <div class="duration-input">
            <input
              :id="`config-${name}`"
              type="number"
              :value="Number(form[name]) / unitSeconds(name)"
              step="any"
              :min="field.min == null ? undefined : field.min / unitSeconds(name)"
              :max="field.max == null ? undefined : field.max / unitSeconds(name)"
              :disabled="!category.can_change || field.locked || saving"
              @input="
                form[name] = Number(($event.target as HTMLInputElement).value) * unitSeconds(name)
              "
            />
            <select v-model="units[name]" :aria-label="`Einheit für ${field.label}`">
              <option value="minutes">Minuten</option>
              <option value="hours">Stunden</option>
              <option value="days">Tage</option>
            </select>
          </div>
        </template>
        <textarea
          v-else-if="field.multiline"
          :id="`config-${name}`"
          v-model="form[name] as string"
          rows="3"
          :maxlength="field.max_length"
          :disabled="!category.can_change || field.locked || saving"
        />
        <input
          v-else
          :id="`config-${name}`"
          v-model="form[name]"
          :type="
            field.secret
              ? 'password'
              : field.type === 'integer'
                ? 'number'
                : field.type === 'time'
                  ? 'time'
                  : 'text'
          "
          :min="field.min"
          :max="field.max"
          :maxlength="field.max_length"
          :autocomplete="field.secret ? 'new-password' : 'off'"
          :disabled="!category.can_change || field.locked || saving"
        />
        <small
          >{{ sourceLabel(field.source)
          }}<template v-if="field.locked"> · Am Host vorgegeben; hier gesperrt</template> ·
          {{ effectiveLabel(field.effective) }}</small
        >
        <small v-if="kind === 'security' && SECURITY_HINTS[name]">{{ SECURITY_HINTS[name] }}</small>
        <small v-if="field.secret"
          >Leer lassen erhält den vorhandenen Wert. Geheimnisse werden nicht zurückgegeben.</small
        >
      </div>
      </template>
      <div v-if="kind === 'push'" class="push-keys">
        <p>
          {{
            values.has_private_key
              ? 'Ein privater Versandschlüssel ist hinterlegt.'
              : 'Es ist noch kein privater Versandschlüssel hinterlegt.'
          }}
        </p>
        <Button
          v-if="category.can_change && !values.has_private_key && !category.fields.subject?.locked"
          type="button"
          label="Versandschlüssel sicher erzeugen"
          :disabled="saving || !form.subject"
          @click="generateKeys"
        />
        <p v-if="!values.has_private_key && !category.fields.subject?.locked">
          Kontaktadresse für die Erzeugung: beispielsweise mailto:admin@example.org. Der Schlüssel
          wird verschlüsselt gespeichert; Push bleibt zunächst ausgeschaltet.
        </p>
        <details
          v-if="
            values.has_private_key && category.can_change && !category.fields.private_key?.locked
          "
        >
          <summary>Vorhandene Schlüssel entfernen</summary>
          <p>
            Push wird ausgeschaltet. Die bestehenden Schlüssel gehen verloren; nach neuer Erzeugung
            müssen sich alle Geräte erneut anmelden.
          </p>
          <label
            ><input v-model="confirmKeyRemoval" type="checkbox" :disabled="saving" /> Ich bestätige
            die Entfernung und die erneute Geräteanmeldung.</label
          >
          <Button
            type="button"
            label="Push ausschalten und Schlüssel entfernen"
            severity="danger"
            outlined
            :disabled="saving || !confirmKeyRemoval"
            @click="removeKeys"
          />
        </details>
        <details>
          <summary>Schlüssel manuell eintragen oder ersetzen</summary>
          <p>
            Bei einem neuen Schlüsselpaar müssen sich alle Geräte erneut anmelden. Vorhandene
            Schlüssel werden durch die automatische Erzeugung nicht ersetzt.
          </p>
          <div
            v-for="name in ['public_key', 'private_key']"
            :key="name"
            class="configuration-field"
          >
            <label :for="`config-${name}`">{{ category.fields[name]?.label }}</label>
            <input
              :id="`config-${name}`"
              v-model="form[name]"
              :type="name === 'private_key' ? 'password' : 'text'"
              autocomplete="new-password"
              :disabled="!category.can_change || category.fields[name]?.locked || saving"
            />
          </div>
        </details>
      </div>
      <p v-if="!category.can_change">
        Du kannst diese Einstellungen ansehen. Änderungen erfordern das entsprechende
        Verwaltungsrecht.
      </p>
      <details class="contract-details">
        <summary>Speicherort, Regeln und Herkunft</summary>
        <p v-for="[name, field] in Object.entries(category.fields)" :key="name">
          <strong>{{ field.label }}:</strong> {{ storageLabel(field.storage) }} ·
          {{ sourceLabel(field.source) }} · {{ effectiveLabel(field.effective)
          }}<template v-if="field.min != null"> · mindestens {{ field.min }}</template
          ><template v-if="field.max != null"> · höchstens {{ field.max }}</template>
        </p>
      </details>
    </form>
  </section>
</template>
<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import Button from 'primevue/button'
import Message from 'primevue/message'
import ToggleSwitch from 'primevue/toggleswitch'
import { MODULE_GROUPS, MODULE_INFO } from '@/composables/moduleCatalog'
import {
  configurationApi,
  configurationError,
  type ConfigurationCategory,
  type ConfigurationValue,
} from '@/api/configuration'
import { useSettingsForm } from '@/composables/useSettingsForms'
import { useClientConfiguration } from '@/composables/useClientConfiguration'
const props = defineProps<{ kind: string, embedded?: boolean }>()
const category = ref<ConfigurationCategory | null>(null)
const values = ref<Record<string, ConfigurationValue>>({})
const form = ref<Record<string, ConfigurationValue>>({})
const units = ref<Record<string, string>>({})
const confirmKeyRemoval = ref(false)
function unitSeconds(name: string) {
  return { minutes: 60, hours: 3600, days: 86400 }[units.value[name] || 'hours'] || 3600
}

const SECURITY_HINTS: Record<string, string> = {
  mfa_reverify_seconds:
    'Wer mit zweitem Faktor angemeldet ist, bestätigt ihn nach dieser Zeit erneut und arbeitet dann ohne neue Anmeldung weiter. Möglich sind 1 bis 30 Tage. Verwaltungskonten brauchen den zweiten Faktor zusätzlich bei jeder Anmeldung.',
  step_up_max_age_seconds:
    'So lange fragt JF-Manager nach einer Bestätigung nicht erneut, etwa bei Exporten oder Änderungen an Rechten. Möglich sind 1 bis 15 Minuten. Abschalten lässt sich die Bestätigung nicht.',
  sso_session_max_age_seconds:
    'Wer sich über den Anmeldedienst anmeldet, muss spätestens nach dieser Zeit wieder dorthin. So verliert ein dort gesperrtes Konto auch dann den Zugang, wenn der Anmeldedienst die Sperre nicht meldet. Möglich sind 1 Stunde bis 30 Tage. Ist die Höchstdauer oben kürzer, gilt diese.',
}

const loading = ref(false),
  saving = ref(false),
  error = ref(''),
  success = ref('')
const { refresh } = useClientConfiguration()
let generation = 0
function sourceLabel(source: string) {
  return (
    {
      default: 'Standardwert',
      computed: 'Abgeleiteter Wert',
      database: 'Organisationseinstellung',
      environment: 'Hostkonfiguration',
    }[source] || source
  )
}
function storageLabel(storage: string) {
  if (storage === 'derived') return 'Aus anderen Einstellungen abgeleitet'
  return storage.includes('encrypted') ? 'Verschlüsselt in der Datenbank' : 'Datenbank'
}
function effectiveLabel(effective: string) {
  return (
    { next_session_check: 'Nächste Sitzungsprüfung', next_push_operation: 'Nächster Push-Vorgang' }[
      effective
    ] || effective
  )
}
const visibleFields = computed(() =>
  Object.entries(category.value?.fields || {}).filter(
    ([name]) => !(props.kind === 'push' && ['public_key', 'private_key'].includes(name)),
  ),
)
// Einstellungen → Module: grouped cards; a module the server knows but the client does not lands under "Allgemein".
const moduleGroups = computed(() => {
  const fields = Object.entries(category.value?.fields || {})
  return MODULE_GROUPS.map((group) => ({
    ...group,
    modules: fields
      .filter(([name]) => (MODULE_INFO[name as keyof typeof MODULE_INFO]?.group ?? 'general') === group.key)
      .map(([name, field]) => {
        const info = MODULE_INFO[name as keyof typeof MODULE_INFO]
        return {
          name,
          field,
          places: info?.places ?? [],
          preview: info?.preview ?? false,
          notes: form.value[name] ? (info?.needs ?? []).filter((need) => form.value[need.module] === false).map((need) => need.text) : [],
        }
      }),
  })).filter((group) => group.modules.length)
})
function initialValue(name: string): ConfigurationValue {
  return category.value?.fields[name]?.secret ? '' : (values.value[name] ?? '')
}
function changes(): Record<string, ConfigurationValue> {
  const result: Record<string, ConfigurationValue> = {}
  for (const [name, field] of Object.entries(category.value?.fields || {})) {
    if (field.locked) continue
    const value = field.type === 'integer' ? Number(form.value[name]) : (form.value[name] ?? '')
    if (value !== initialValue(name) && !(field.secret && !value)) result[name] = value
  }
  return result
}
const dirty = computed(() => Object.keys(changes()).length > 0)
function defaultUnit(name: string) {
  if (name.startsWith('step_up_')) return 'minutes'
  return name.startsWith('privileged_') ? 'hours' : 'days'
}
function reset() {
  confirmKeyRemoval.value = false
  for (const name of Object.keys(category.value?.fields || {})) {
    if (!units.value[name]) units.value[name] = defaultUnit(name)
  }
  form.value = Object.fromEntries(
    Object.keys(category.value?.fields || {}).map((name) => [name, initialValue(name)]),
  )
  error.value = ''
  success.value = ''
}
async function load() {
  const token = ++generation
  loading.value = true
  category.value = null
  error.value = ''
  success.value = ''
  try {
    const [catalog, response] = await Promise.all([
      configurationApi.catalog(),
      configurationApi.get(props.kind),
    ])
    if (token !== generation) return
    const contract = catalog.data.categories[props.kind]
    if (!contract) throw new Error('permission')
    category.value = contract
    values.value = response.data
    reset()
  } catch (err) {
    if (token === generation) error.value = configurationError(err)
  } finally {
    if (token === generation) loading.value = false
  }
}
async function save() {
  if (!category.value?.can_change || !dirty.value || saving.value) return
  saving.value = true
  error.value = ''
  success.value = ''
  try {
    const response = await configurationApi.update(props.kind, changes())
    for (const name of Object.keys(changes())) {
      const field = category.value.fields[name]
      if (field && field.source !== 'environment') field.source = 'database'
    }
    values.value = response.data
    reset()
    success.value = 'Einstellungen gespeichert.'
    if (['training', 'vocabulary', 'modules'].includes(props.kind))
      void refresh().catch(() => {
        /* New clients still read saved DB defaults. */
      })
  } catch (err) {
    error.value = configurationError(err)
  } finally {
    saving.value = false
  }
}
async function generateKeys() {
  saving.value = true
  error.value = ''
  success.value = ''
  try {
    const response = await configurationApi.generatePushKeys(String(form.value.subject || ''))
    values.value = response.data
    reset()
    success.value = 'Versandschlüssel erzeugt. Push kann jetzt aktiviert werden.'
  } catch (err) {
    error.value = configurationError(err)
  } finally {
    saving.value = false
  }
}
async function removeKeys() {
  if (
    !confirmKeyRemoval.value ||
    !category.value?.can_change ||
    category.value.fields.private_key?.locked
  )
    return
  saving.value = true
  error.value = ''
  success.value = ''
  try {
    const response = await configurationApi.update('push', {
      enabled: false,
      public_key: '',
      private_key: '',
      subject: '',
    })
    values.value = response.data
    reset()
    success.value =
      'Push ausgeschaltet und Schlüssel entfernt. Ein neues Schlüsselpaar kann jetzt erzeugt werden.'
  } catch (err) {
    error.value = configurationError(err)
  } finally {
    saving.value = false
  }
}
const formElement = ref<HTMLFormElement | null>(null)
useSettingsForm({
  title: () => category.value?.label ?? 'Einstellungen',
  dirty: () => !!category.value?.can_change && dirty.value,
  saving: () => saving.value,
  form: formElement,
  reset,
})
onBeforeUnmount(() => {
  generation++
})
watch(() => props.kind, load, { immediate: true })
</script>
<style scoped>
/* On its own page the form is a page card; embedded (privacy) it sits inside a tab. */
.configuration-section--card {
  padding: var(--jf-space-3);
  background: var(--jf-color-card);
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-lg);
  box-shadow: var(--jf-shadow-sm);
}
@media (max-width: 480px) {
  .configuration-section--card {
    padding: var(--jf-space-2);
  }
}
.configuration-section > :first-child {
  margin-top: 0;
}
p,
small {
  line-height: 1.6;
}
.configuration-field {
  display: grid;
  grid-template-columns: minmax(0, 2fr) minmax(0, 1.4fr);
  gap: 0.25rem var(--jf-space-3);
  align-items: center;
  padding: var(--jf-space-1-5) 0;
}
.configuration-field + .configuration-field {
  border-top: 1px solid var(--jf-color-border);
}
/* Name and explanations on the left, the control on the right. */
.configuration-field > label,
.configuration-field > small {
  grid-column: 1;
}
.configuration-field > :is(input, textarea, .duration-input) {
  grid-column: 2;
  grid-row: 1 / span 3;
}
.configuration-field--switch > .p-toggleswitch {
  grid-column: 2;
  grid-row: 1 / span 3;
  justify-self: end;
}
@media (max-width: 640px) {
  .configuration-field:not(.configuration-field--switch) {
    grid-template-columns: minmax(0, 1fr);
  }
  .configuration-field:not(.configuration-field--switch) > :is(input, textarea, .duration-input) {
    grid-column: 1;
    grid-row: auto;
  }
  .configuration-field--switch {
    grid-template-columns: minmax(0, 1fr) auto;
  }
}
.configuration-field label {
  font-weight: 600;
}
.configuration-field input:not([type='checkbox']),
.configuration-field textarea {
  width: 100%;
  font: inherit;
  resize: vertical;
  min-height: 44px;
  padding: 0.65rem;
  background: var(--p-form-field-background);
  color: var(--p-form-field-color);
  border: 1px solid var(--p-form-field-border-color);
  border-radius: 6px;
}
small {
  color: var(--jf-color-text-muted);
}
.duration-input {
  display: flex;
  gap: 0.75rem;
}
.duration-input select {
  min-width: 90px;
  min-height: 44px;
  background: var(--p-form-field-background);
  color: var(--jf-color-text);
  border: 1px solid var(--p-form-field-border-color);
  border-radius: 6px;
}
.push-keys {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--jf-space-1);
  padding-top: var(--jf-space-2);
  border-top: 1px solid var(--jf-color-border);
}
.push-keys p {
  margin: 0;
}
.push-keys details {
  width: 100%;
}
.contract-details {
  margin-top: var(--jf-space-2);
  color: var(--jf-color-text-muted);
  font-size: var(--jf-text-sm);
}
.module-groups { display: grid; gap: var(--jf-space-3); margin-top: var(--jf-space-3); }
.module-group { display: grid; gap: var(--jf-space-1-5); }
.module-group h3 { margin: 0; color: var(--jf-color-text-muted); text-transform: uppercase; font-size: var(--jf-text-xs); letter-spacing: 0.08em; font-weight: var(--jf-weight-bold); }
.module-card { display: flex; gap: var(--jf-space-2); align-items: flex-start; padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
.module-card.is-off { background: var(--jf-color-ground); }
.module-card__text { flex: 1; min-width: 0; display: grid; gap: var(--jf-space-0-5); }
.module-card__preview {
  margin-left: var(--jf-space-1);
  padding: 2px 8px;
  border: 1px solid var(--jf-color-border);
  border-radius: 999px;
  color: var(--jf-color-text-muted);
  font-size: var(--jf-text-xs);
  font-weight: var(--jf-weight-semibold);
}
.module-card__name { font-weight: var(--jf-weight-semibold); font-size: var(--jf-text-md); }
.module-card__help { margin: 0; }
.module-card__places { margin: var(--jf-space-0-5) 0 0; display: flex; flex-wrap: wrap; gap: var(--jf-space-0-5); align-items: center; }
.module-card__places-label { color: var(--jf-color-text-muted); font-size: var(--jf-text-xs); }
.module-card__place { padding: 1px var(--jf-space-1); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-sm); font-size: var(--jf-text-xs); }
.module-card__note { margin: 0; color: var(--jf-color-warning); font-size: var(--jf-text-sm); }
summary {
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: var(--jf-space-1);
  min-height: 44px;
  list-style: none;
}
summary::before {
  content: '›';
  font-size: 1.25em;
}
details[open] > summary::before {
  transform: rotate(90deg);
}
input:focus-visible,
summary:focus-visible {
  outline: var(--jf-focus-ring);
}
</style>
