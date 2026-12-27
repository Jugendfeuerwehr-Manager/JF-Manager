<template>
  <Dialog
    :visible="visible"
    :header="template ? 'Vorlage bearbeiten' : 'Vorlage hochladen'"
    modal
    :draggable="false"
    :closable="!store.saving"
    :style="{ width: 'min(560px, 95vw)' }"
    @update:visible="(value: boolean) => { if (!value) emit('close') }"
  >
    <form id="document-template-form" class="template-form" @submit.prevent="submit">
      <div class="template-form__field">
        <label for="template-file">{{ template ? 'Neue Datei (optional)' : 'Datei (DOCX oder PPTX)' }}</label>
        <input id="template-file" type="file" accept=".docx,.pptx" :required="!template" @change="onFile" />
        <small v-if="template && !file">Aktuell: {{ template.original_filename }}</small>
      </div>
      <div class="template-form__field">
        <label for="template-name">Name</label>
        <InputText id="template-name" v-model="name" required maxlength="150" autocomplete="off" />
      </div>
      <div class="template-form__field">
        <label for="template-description">Beschreibung (optional)</label>
        <InputText id="template-description" v-model="description" maxlength="300" autocomplete="off" />
      </div>
      <div v-if="moduleEnabled('operations')" class="template-form__field">
        <label for="template-kind">Art</label>
        <Select v-model="kind" input-id="template-kind" :options="KINDS" option-label="label" option-value="value" />
        <small v-if="kind === 'operation'">Nur Word. Erscheint im Einsatz unter „Einsatzbestätigung“ und nutzt die Platzhalter für Einsätze.</small>
      </div>
      <div class="template-form__field">
        <label for="template-scope">Gilt für</label>
        <Select v-model="scope" input-id="template-scope" :options="scopes" option-label="name" option-value="id" />
      </div>
      <div class="template-form__check">
        <Checkbox v-model="active" input-id="template-active" binary />
        <label for="template-active">Aktiv, also beim Erstellen auswählbar</label>
      </div>
      <Message v-if="store.error" severity="error" :closable="false">{{ store.error }}</Message>
    </form>
    <template #footer>
      <Button label="Abbrechen" severity="secondary" outlined :disabled="store.saving" @click="emit('close')" />
      <Button
        type="submit"
        form="document-template-form"
        :label="template ? 'Speichern' : 'Hochladen'"
        :disabled="!name.trim() || (!template && !file)"
        :loading="store.saving"
      />
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import { useDocumentTemplatesStore } from '@/stores/documentTemplates'
import { moduleEnabled } from '@/composables/useClientConfiguration'
import type { DocumentTemplate, DocumentTemplateKind } from '@/types/documents'

/** Select value of the organisation; PrimeVue treats null as "nothing selected". */
const ORGANISATION = 0
const KINDS: { value: DocumentTemplateKind; label: string }[] = [
  { value: 'member', label: 'Mitglieder (Urkunde, Brief)' },
  { value: 'operation', label: 'Einsatzbestätigung' },
]

interface Props {
  visible: boolean
  /** null: upload a new template */
  template: DocumentTemplate | null
  /** Where the template may live; id 0 is the whole organisation. */
  scopes: { id: number; name: string }[]
  defaultScope: number
}

const props = defineProps<Props>()
const emit = defineEmits<{ close: []; saved: [] }>()

const store = useDocumentTemplatesStore()
const file = ref<File | null>(null)
const name = ref('')
const description = ref('')
const scope = ref(ORGANISATION)
const active = ref(true)
const kind = ref<DocumentTemplateKind>('member')

watch(
  () => props.visible,
  (visible) => {
    if (!visible) return
    store.clearError()
    file.value = null
    name.value = props.template?.name ?? ''
    description.value = props.template?.description ?? ''
    kind.value = props.template?.kind ?? 'member'
    scope.value = props.template ? (props.template.department ?? ORGANISATION) : props.defaultScope
    active.value = props.template?.is_active ?? true
  },
  { immediate: true },
)

function onFile(event: Event) {
  file.value = (event.target as HTMLInputElement).files?.[0] ?? null
  store.clearError()
  if (file.value && !name.value.trim()) name.value = file.value.name.replace(/\.(docx|pptx)$/i, '').slice(0, 150)
}

async function submit() {
  const data = {
    name: name.value.trim(),
    description: description.value.trim(),
    kind: kind.value,
    department: scope.value === ORGANISATION ? null : scope.value,
    is_active: active.value,
    file: file.value,
  }
  if (await store.save(data, props.template?.id)) emit('saved')
}
</script>

<style scoped>
.template-form {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-2);
}

.template-form__field {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-0-5);
}

.template-form__field label {
  font-weight: var(--jf-weight-semibold);
}

.template-form small {
  color: var(--jf-color-text-muted);
}

.template-form__check {
  display: flex;
  align-items: center;
  gap: var(--jf-space-1);
}
</style>
