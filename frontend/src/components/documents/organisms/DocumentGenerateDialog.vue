<template>
  <Dialog
    :visible="visible"
    header="Dokument erstellen"
    modal
    :draggable="false"
    :closable="!store.generating"
    :style="{ width: 'min(560px, 95vw)' }"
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
      <Button label="Vorlagen verwalten" text class="generate__manage" :disabled="store.generating" @click="emit('manage')" />
      <Button label="Abbrechen" severity="secondary" outlined :disabled="store.generating" @click="emit('close')" />
      <Button
        type="submit"
        form="document-generate"
        :label="presentation ? 'PowerPoint-Datei erstellen' : 'Word-Datei erstellen'"
        :icon="presentation ? 'pi pi-desktop' : 'pi pi-file-word'"
        :disabled="!template || !count || tooMany"
        :loading="store.generating"
      />
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'
import RadioButton from 'primevue/radiobutton'
import Select from 'primevue/select'
import StateView from '@/components/common/StateView.vue'
import { isPresentation, MAX_DOCUMENT_MEMBERS, useDocumentTemplatesStore } from '@/stores/documentTemplates'
import type { MemberListParams } from '@/api/members'

interface Props {
  visible: boolean
  /** Ids of the members ticked in the list, in list order. */
  selected: number[]
  /** Filters of the list, for "all matches". */
  filters: MemberListParams
  matchCount: number
}

const props = defineProps<Props>()
const emit = defineEmits<{ close: []; manage: []; done: [count: number] }>()

const store = useDocumentTemplatesStore()
const templateId = ref<number | null>(null)
const scope = ref<'selected' | 'matches'>('matches')

const template = computed(() => store.activeTemplates.find((entry) => entry.id === templateId.value) ?? null)
const presentation = computed(() => template.value !== null && isPresentation(template.value))
const count = computed(() => (scope.value === 'selected' ? props.selected.length : props.matchCount))
const tooMany = computed(() => count.value > MAX_DOCUMENT_MEMBERS)

watch(
  () => props.visible,
  async (visible) => {
    if (!visible) return
    scope.value = props.selected.length ? 'selected' : 'matches'
    await store.fetchTemplates()
    const only = store.activeTemplates.length === 1 ? store.activeTemplates[0]!.id : null
    templateId.value = template.value?.id ?? only
  },
  { immediate: true },
)

async function submit() {
  if (!template.value || !count.value || tooMany.value) return
  const total = count.value
  if (await store.generate(template.value, scope.value === 'selected' ? props.selected : props.filters)) {
    emit('done', total)
  }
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
