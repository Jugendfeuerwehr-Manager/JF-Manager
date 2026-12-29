<template>
  <AppDialog
    :visible="visible"
    :header="saved ? 'Vorlage gespeichert' : target ? 'Vorlage bearbeiten' : 'Vorlage hochladen'"
    :closable="!store.saving"
    :style="{ width: 'min(560px, 95vw)' }"
    @update:visible="(value: boolean) => { if (!value) emit('close') }"
  >
    <div v-if="saved" class="template-form">
      <p class="template-form__intro">
        Diese Felder kennt der JF-Manager nicht. Du füllst sie jedes Mal aus, wenn du mit der Vorlage ein Dokument erstellst.
      </p>
      <ul class="template-form__fields">
        <li v-for="field in saved.custom_fields" :key="field.key">
          <code>{{ tag(field.key) }}</code>
          <span v-if="field.similar" class="template-form__similar">
            <i class="pi pi-exclamation-triangle" aria-hidden="true" /> Tippfehler? Es gibt „{{ field.similar }}“.
          </span>
        </li>
      </ul>
      <p v-if="saved.custom_fields.some((field) => field.similar)" class="template-form__intro">
        Einen Tippfehler korrigierst du in der Datei und lädst sie über „Datei ersetzen“ neu hoch.
      </p>
    </div>
    <form v-else id="document-template-form" class="template-form" @submit.prevent="submit">
      <div class="template-form__field">
        <label for="template-file">{{ target ? 'Neue Datei (optional)' : 'Datei (DOCX oder PPTX)' }}</label>
        <input id="template-file" type="file" accept=".docx,.pptx" :required="!target" @change="onFile" />
        <small v-if="target && !file">Aktuell: {{ target.original_filename }}</small>
      </div>
      <div class="template-form__field">
        <label for="template-name">Name</label>
        <InputText id="template-name" v-model="name" required maxlength="150" autocomplete="off" />
      </div>
      <div class="template-form__field">
        <label for="template-description">Beschreibung (optional)</label>
        <InputText id="template-description" v-model="description" maxlength="300" autocomplete="off" />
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
    <template v-if="saved" #footer>
      <Button label="Datei ersetzen" severity="secondary" outlined @click="replaceFile" />
      <Button label="Fertig" @click="emit('close')" />
    </template>
    <template v-else #footer>
      <Button label="Abbrechen" severity="secondary" outlined :disabled="store.saving" @click="emit('close')" />
      <Button
        type="submit"
        form="document-template-form"
        :label="target ? 'Speichern' : 'Hochladen'"
        :disabled="!name.trim() || (!target && !file)"
        :loading="store.saving"
      />
    </template>
  </AppDialog>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import AppDialog from '@/components/common/AppDialog.vue'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import { useDocumentTemplatesStore } from '@/stores/documentTemplates'
import type { DocumentTemplate } from '@/types/documents'

/** Select value of the organisation; PrimeVue treats null as "nothing selected". */
const ORGANISATION = 0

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
/** Set after an upload whose own fields the user should see before going on. */
const saved = ref<DocumentTemplate | null>(null)
/** The template to change: the given one, or the one just uploaded. */
const target = ref<DocumentTemplate | null>(null)

watch(
  () => props.visible,
  (visible) => {
    if (!visible) return
    store.clearError()
    file.value = null
    saved.value = null
    target.value = props.template
    name.value = props.template?.name ?? ''
    description.value = props.template?.description ?? ''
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
    department: scope.value === ORGANISATION ? null : scope.value,
    is_active: active.value,
    file: file.value,
  }
  const result = await store.save(data, target.value?.id)
  if (!result) return
  if (!file.value || !result.custom_fields.length) {
    emit('saved')
    return
  }
  target.value = result
  saved.value = result
}

function tag(key: string) {
  return `{{ ${key} }}`
}

function replaceFile() {
  file.value = null
  saved.value = null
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

.template-form__intro { margin: 0; }

.template-form__fields {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-1);
  margin: 0;
  padding: 0;
  list-style: none;
}

.template-form__fields li {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--jf-space-1);
}

.template-form__fields code {
  padding: 2px 6px;
  border-radius: var(--jf-radius-md);
  background: var(--surface-hover);
  color: var(--jf-color-text);
  overflow-wrap: anywhere;
}

.template-form__similar { font-size: var(--jf-text-sm); }

.template-form__check {
  display: flex;
  align-items: center;
  gap: var(--jf-space-1);
}
</style>
