<template>
  <Dialog
    :visible="visible"
    :header="block ? block.title : 'Block bearbeiten'"
    :style="{ width: '1080px', maxWidth: 'calc(100vw - 24px)' }"
    modal
    @update:visible="emit('update:visible', $event)"
  >
    <div v-if="block" class="block-edit-layout">
      <div class="edit-main">
        <div v-if="linked.length" class="linked-note" role="note">
          <p>
            <i class="pi pi-link" aria-hidden="true"></i>
            <strong>Verknüpfte Station.</strong>
            Titel, Ablauf, Ort, Lernziel, Sicherheit, Ausbilder und Material gelten auch für
            {{ linkedGroups }}. Zeiten und Gruppen bleiben je Baustein.
          </p>
          <div class="linked-note__detach">
            <Checkbox v-model="detach" input-id="block-detach" binary />
            <label for="block-detach">Nur für diese Gruppe ändern (Verknüpfung lösen)</label>
          </div>
        </div>
        <BlockFormFields
          v-model="content"
          v-model:instructors="instructors"
          block-type="training"
          id-prefix="block"
          :block-id="block.id > 0 ? block.id : null"
          :content-label="plan.kind === 'station' ? 'Ablauf' : 'Inhalt'"
          :show-planning-notes="plan.kind === 'station' || plan.kind === 'block'"
          :session-id="plannerStore.sessionId"
          media-hint="Speichere den Plan zuerst, um Bilder und Anhänge hinzuzufügen."
        >
          <template #facts>
            <div class="field">
              <label for="block-kind">Art</label>
              <Select input-id="block-kind" v-model="plan.kind" :options="kindOptions" option-label="label" option-value="value" />
            </div>
            <div class="field">
              <label for="block-location">Ort</label>
              <InputText id="block-location" v-model="plan.location" class="w-full" placeholder="z. B. Übungshof, Hydrant Nord" />
            </div>
            <div class="field">
              <label for="block-offset">Start-Offset (Min.)</label>
              <InputNumber input-id="block-offset" v-model="plan.start_offset_minutes" :min="0" class="w-full" />
            </div>
            <div class="field">
              <label for="block-groups">Gruppen (leer = alle Gruppen)</label>
              <MultiSelect input-id="block-groups" v-model="plan.group_ids" :options="groupChoices" option-label="name" option-value="id" />
            </div>
          </template>
        </BlockFormFields>
      </div>
    </div>

    <template #footer>
      <div class="footer-left">
        <template v-if="isAlreadyInLibrary">
          <Button
            label="Vorlage aktualisieren"
            icon="pi pi-sync"
            severity="secondary"
            outlined
            size="small"
            :loading="savingToLibrary"
            v-tooltip.top="'Bibliotheksvorlage mit aktuellem Inhalt überschreiben'"
            @click="updateLibraryBlock"
          />
          <Button
            label="Als neue Version"
            icon="pi pi-copy"
            severity="secondary"
            outlined
            size="small"
            :loading="savingToLibrary"
            v-tooltip.top="'Neuen Bibliotheksbaustein aus aktuellem Inhalt erstellen'"
            @click="saveToLibrary"
          />
        </template>
        <Button
          v-else
          label="In Bibliothek speichern"
          icon="pi pi-bookmark"
          severity="secondary"
          outlined
          size="small"
          :loading="savingToLibrary"
          @click="saveToLibrary"
        />
      </div>
      <Button label="Abbrechen" severity="secondary" outlined @click="emit('update:visible', false)" />
      <Button label="Übernehmen" icon="pi pi-check" :loading="saving" :disabled="plannerStore.saving" @click="save" />
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, watch, computed } from 'vue'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import InputNumber from 'primevue/inputnumber'
import MultiSelect from 'primevue/multiselect'
import Select from 'primevue/select'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import { useToast } from 'primevue/usetoast'
import BlockFormFields from './BlockFormFields.vue'
import { useTrainingPlannerStore } from '@/stores/trainingPlanner'
import { useLibraryStore } from '@/stores/library'
import {
  BLOCK_KIND_LABELS, type BlockFormValue, type BlockKind, type InstructorMini, type LibraryBlockCreate, type PlannerBlock,
} from '@/types/training'
import { getApiErrorMessage } from '@/utils/apiError'

interface Props {
  visible: boolean
  block: PlannerBlock | null
}

const props = defineProps<Props>()
const emit = defineEmits<{
  'update:visible': [v: boolean]
  saved: [blockId: number]
}>()

const plannerStore = useTrainingPlannerStore()
const libraryStore = useLibraryStore()
const toast = useToast()
const saving = ref(false)
const savingToLibrary = ref(false)

const groupChoices = computed(() => Array.from(new Map([
  ...(plannerStore.session?.groups ?? []), ...plannerStore.blocks.flatMap((b) => b.groups),
].map((g) => [g.id, g])).values()))

const isAlreadyInLibrary = computed(() => props.block?.library_block != null)

// Content fields are the same as in the library (BlockFormFields); plan fields stay here.
const content = ref<BlockFormValue>({
  title: '', content: '', duration_minutes: 15, color: '', nextcloud_folder_url: '',
  learning_objective: '', safety_notes: '', materials: [],
})
const plan = ref({ kind: 'block' as BlockKind, location: '', start_offset_minutes: 0, group_ids: [] as number[] })
const instructors = ref<InstructorMini[]>([])

// Rotation: same station for other groups, edited together unless detached.
const linked = computed(() => (props.block ? plannerStore.linkedBlocks(props.block.id) : []))
const linkedGroups = computed(() => {
  const names = linked.value.map((b) => (b.allGroups ? 'alle Gruppen' : b.groups.map((g) => g.name).join(', ')))
  return [...new Set(names)].join(' und ') || 'die anderen Gruppen'
})
const detach = ref(false)

const kindOptions = (Object.entries(BLOCK_KIND_LABELS) as Array<[BlockKind, string]>).map(([value, label]) => ({ value, label }))

watch(() => [props.block, props.visible] as const, ([b, visible]) => {
  if (b && visible) {
    detach.value = false
    content.value = {
      title: b.title,
      content: b.content ?? '',
      duration_minutes: b.duration_minutes,
      color: b.color ?? '',
      nextcloud_folder_url: b.nextcloud_folder_url ?? '',
      learning_objective: b.learning_objective ?? '',
      safety_notes: b.safety_notes ?? '',
      materials: (b.materials ?? []).map((m) => ({ ...m })),
    }
    plan.value = {
      kind: b.kind ?? 'block',
      location: b.location ?? '',
      start_offset_minutes: b.start_offset_minutes ?? 0,
      group_ids: [...b.groupIds],
    }
    instructors.value = [...(b.instructors ?? [])]
  }
}, { immediate: true })

async function save() {
  if (!props.block) return
  saving.value = true
  try {
    await plannerStore.updateBlockContent(props.block.id, {
      ...content.value, ...plan.value, instructors: instructors.value, materials: filledMaterials(),
      ...(detach.value ? { station_key: null } : {}),
    })
    emit('saved', props.block.id)
    emit('update:visible', false)
  } catch {
    toast.add({ severity: 'error', summary: 'Nicht übernommen', detail: 'Bitte warte, bis der Plan gespeichert ist.', life: 8000 })
  } finally {
    saving.value = false
  }
}

function filledMaterials() {
  return content.value.materials.filter((m) => m.item || m.label.trim())
}

/** Library and plan share the content fields; the backend keeps only central items linked. */
function libraryPayload(): LibraryBlockCreate {
  const { duration_minutes, ...rest } = content.value
  return { ...rest, default_duration_minutes: duration_minutes, materials: filledMaterials() }
}

async function saveToLibrary() {
  if (!props.block) return
  savingToLibrary.value = true
  try {
    await libraryStore.createBlock(libraryPayload())
    toast.add({ severity: 'success', summary: 'In Bibliothek gespeichert', detail: `"${content.value.title}" wurde zur Bibliothek hinzugefügt.`, life: 3500 })
  } catch (err) {
    toast.add({ severity: 'error', summary: 'Fehler', detail: getApiErrorMessage(err, 'Baustein konnte nicht in die Bibliothek gespeichert werden.'), life: 8000 })
  } finally {
    savingToLibrary.value = false
  }
}

async function updateLibraryBlock() {
  if (!props.block?.library_block) return
  savingToLibrary.value = true
  try {
    await libraryStore.updateBlock(props.block.library_block, libraryPayload())
    toast.add({ severity: 'success', summary: 'Vorlage aktualisiert', detail: `"${content.value.title}" wurde in der Bibliothek aktualisiert.`, life: 3500 })
  } catch (err) {
    toast.add({ severity: 'error', summary: 'Fehler', detail: getApiErrorMessage(err, 'Vorlage konnte nicht aktualisiert werden.'), life: 8000 })
  } finally {
    savingToLibrary.value = false
  }
}
</script>

<style scoped>
.block-edit-layout { display: flex; flex-direction: column; gap: var(--jf-space-2); }
.edit-main { display: flex; flex-direction: column; gap: var(--jf-space-2); }
.linked-note { display: grid; gap: var(--jf-space-1); padding: var(--jf-space-1-5) var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); background: var(--jf-color-ground); font-size: var(--jf-text-sm); }
.linked-note p { margin: 0; }
.linked-note .pi { margin-right: 0.35rem; }
.linked-note__detach { display: flex; align-items: center; gap: var(--jf-space-1); min-height: var(--jf-touch-target); }
.field { display: flex; flex-direction: column; gap: 0.35rem; min-width: 0; }
.field > label { font-size: var(--jf-text-sm); font-weight: var(--jf-weight-medium); color: var(--jf-color-text-muted); }
.footer-left { flex: 1; display: flex; align-items: center; gap: 0.5rem; flex-wrap: wrap; }
</style>
