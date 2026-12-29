<template>
  <AppDialog
    :visible="visible"
    :header="step === 'fields' ? 'Eigene Felder ausfüllen' : 'Dokument erstellen'"
    :closable="!store.generating"
    :style="{ width: step === 'fields' ? 'min(820px, 95vw)' : 'min(620px, 95vw)' }"
    @update:visible="(value: boolean) => { if (!value) emit('close') }"
  >
    <StateView v-if="store.loading" kind="loading" />
    <StateView
      v-else-if="!store.activeTemplates.length && !store.error"
      kind="empty"
      title="Noch keine Vorlage"
      message="Lade zuerst eine Word- oder PowerPoint-Datei mit Platzhaltern hoch, zum Beispiel eine Urkunde oder einen Brief."
    >
      <Button label="Zu den Vorlagen" icon="pi pi-file-word" @click="emit('manage')" />
    </StateView>
    <form v-else-if="step === 'fields' && template" id="document-generate" class="generate" @submit.prevent="create">
      <CustomFieldsForm v-model:entries="entries" :fields="template.custom_fields" :recipients="recipients" />
      <p v-if="empty" class="generate__hint">
        {{ empty === 1 ? 'Eine Angabe ist' : `${empty} Angaben sind` }} noch leer. Ohne Inhalt bleibt die Stelle im Dokument frei.
      </p>
      <Message v-if="store.error" severity="error" :closable="false">{{ store.error }}</Message>
    </form>
    <form v-else id="document-generate" class="generate" @submit.prevent="submit">
      <p class="generate__intro">Du erhältst eine Datei im Format der Vorlage. Jedes Mitglied beginnt darin auf einer neuen Seite oder Folie.</p>

      <div class="generate__field">
        <label for="document-template">Vorlage</label>
        <Select
          v-model="templateId"
          input-id="document-template"
          :options="store.activeTemplates"
          option-label="name"
          option-value="id"
          placeholder="Vorlage wählen"
        />
        <small v-if="template?.description">{{ template.description }}</small>
        <small v-if="template?.custom_fields.length">
          Im nächsten Schritt füllst du aus: {{ template.custom_fields.map((field) => customFieldLabel(field.key)).join(', ') }}.
        </small>
      </div>

      <fieldset class="generate__members">
        <legend>Für wen?</legend>
        <div v-if="selected.length" class="generate__option">
          <RadioButton v-model="scope" input-id="document-selected" name="document-scope" value="selected" />
          <label for="document-selected">Ausgewählte Mitglieder ({{ selected.length }})</label>
        </div>
        <div class="generate__option">
          <RadioButton v-model="scope" input-id="document-matches" name="document-scope" value="matches" />
          <label for="document-matches">Alle Mitglieder der aktuellen Suche und Filter ({{ matchCount }})</label>
        </div>
        <small v-if="!selected.length">Einzelne Mitglieder wählst du vorher über die Kästchen in der Liste aus.</small>
      </fieldset>

      <Message v-if="tooMany" severity="warn" :closable="false">
        Höchstens {{ MAX_DOCUMENT_MEMBERS }} Mitglieder auf einmal. Bitte filtern oder weniger auswählen.
      </Message>
      <Message v-if="store.error" severity="error" :closable="false">{{ store.error }}</Message>
      <p class="generate__hint">
        Die Datei enthält personenbezogene Daten. Der Abruf wird wie ein Export protokolliert.
      </p>
    </form>

    <template v-if="store.activeTemplates.length" #footer>
      <Button v-if="step === 'fields'" label="Zurück" severity="secondary" outlined class="generate__manage" :disabled="store.generating" @click="back" />
      <Button v-else label="Vorlagen verwalten" text class="generate__manage" :disabled="store.generating" @click="emit('manage')" />
      <Button label="Abbrechen" severity="secondary" outlined :disabled="store.generating" @click="emit('close')" />
      <Button
        type="submit"
        form="document-generate"
        :label="asksFields ? 'Weiter' : presentation ? 'PowerPoint-Datei erstellen' : 'Word-Datei erstellen'"
        :icon="asksFields ? undefined : presentation ? 'pi pi-desktop' : 'pi pi-file-word'"
        :disabled="!template || !count || tooMany"
        :loading="store.generating || loadingRecipients"
      />
    </template>
  </AppDialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import Button from 'primevue/button'
import AppDialog from '@/components/common/AppDialog.vue'
import Message from 'primevue/message'
import RadioButton from 'primevue/radiobutton'
import Select from 'primevue/select'
import CustomFieldsForm from './CustomFieldsForm.vue'
import StateView from '@/components/common/StateView.vue'
import { isPresentation, MAX_DOCUMENT_MEMBERS, useDocumentTemplatesStore } from '@/stores/documentTemplates'
import type { MemberListParams } from '@/api/members'
import type { CustomFieldEntry, DocumentRecipient } from '@/types/documents'
import { countEmpty, customFieldLabel, emptyEntry, toDocumentEntries } from '@/utils/customFields'

interface Props {
  visible: boolean
  /** The members ticked in the list, in list order. */
  selected: DocumentRecipient[]
  /** Filters of the list, for "all matches". */
  filters: MemberListParams
  matchCount: number
}

const props = defineProps<Props>()
const emit = defineEmits<{ close: []; manage: []; done: [count: number] }>()

const store = useDocumentTemplatesStore()
const templateId = ref<number | null>(null)
const scope = ref<'selected' | 'matches'>('matches')

const step = ref<'choice' | 'fields'>('choice')
const recipients = ref<DocumentRecipient[]>([])
const loadingRecipients = ref(false)
/** Kept when the window is closed by accident, until a document was created or another template is chosen. */
const entries = ref<Record<string, CustomFieldEntry>>({})
let created = false

const template = computed(() => store.activeTemplates.find((entry) => entry.id === templateId.value) ?? null)
const presentation = computed(() => template.value !== null && isPresentation(template.value))
const count = computed(() => (scope.value === 'selected' ? props.selected.length : props.matchCount))
/** The template has fields of its own, and they come next. */
const asksFields = computed(() => step.value === 'choice' && !!template.value?.custom_fields.length)
const empty = computed(() => countEmpty(template.value?.custom_fields ?? [], entries.value, recipients.value))
const tooMany = computed(() => count.value > MAX_DOCUMENT_MEMBERS)

watch(
  () => props.visible,
  async (visible) => {
    if (!visible) return
    step.value = 'choice'
    if (created) entries.value = {}
    created = false
    scope.value = props.selected.length ? 'selected' : 'matches'
    await store.fetchTemplates()
    const only = store.activeTemplates.length === 1 ? store.activeTemplates[0]!.id : null
    templateId.value = template.value?.id ?? only
  },
  { immediate: true },
)

watch(templateId, () => { entries.value = {} })

/** Either creates the document or goes on to the template's own fields. */
async function submit() {
  if (!template.value || !count.value || tooMany.value || loadingRecipients.value) return
  loadingRecipients.value = true
  const members = scope.value === 'selected' ? props.selected : await store.fetchRecipients(props.filters)
  loadingRecipients.value = false
  if (!members) return
  recipients.value = members
  if (!asksFields.value) {
    await create()
    return
  }
  entries.value = Object.fromEntries(
    template.value.custom_fields.map(({ key }) => [key, entries.value[key] ?? emptyEntry()]),
  )
  step.value = 'fields'
}

async function create() {
  if (!template.value || store.generating) return
  const fields = template.value.custom_fields
  const total = recipients.value.length
  const values = fields.length ? toDocumentEntries(fields, entries.value, recipients.value) : undefined
  if (!(await store.generate(template.value, recipients.value.map(({ id }) => id), values))) return
  created = true
  emit('done', total)
}

function back() {
  store.clearError()
  step.value = 'choice'
}
</script>

<style scoped>
.generate {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-2);
}

.generate__intro,
.generate__hint {
  margin: 0;
}

.generate__hint,
.generate small {
  font-size: var(--jf-text-sm);
  color: var(--jf-color-text-muted);
}

.generate__field {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-0-5);
}

.generate__field label,
.generate__members legend {
  font-weight: var(--jf-weight-semibold);
}

.generate__members {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-1);
  margin: 0;
  padding: 0;
  border: 0;
}

.generate__option {
  display: flex;
  align-items: center;
  gap: var(--jf-space-1);
}

.generate__manage {
  margin-right: auto;
}
</style>
