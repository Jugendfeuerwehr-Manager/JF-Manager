<template>
  <form class="library-block-form" novalidate @submit.prevent="submit">
    <BlockFormFields
      v-model="content"
      block-type="library"
      id-prefix="lb"
      :block-id="currentBlockId"
      :submitted="submitted"
      :search-materials="libraryStore.searchMaterials"
      material-hint="Nur zentrale Inventarartikel lassen sich verknüpfen, alles andere bleibt Freitext. Beim Einplanen wird die Liste in den Trainingsblock übernommen."
    >
      <template #facts>
        <div class="field">
          <label for="lb-description">Kurzbeschreibung</label>
          <Textarea id="lb-description" v-model="meta.description" rows="2" auto-resize class="w-full" />
          <small class="field-hint">Erscheint auf der Karte und in Suchtreffern.</small>
        </div>
        <div class="field">
          <label for="lb-category">Kategorie</label>
          <Select
            v-model="meta.category_id"
            input-id="lb-category"
            :options="categories"
            option-label="name"
            option-value="id"
            show-clear
            placeholder="Keine Kategorie"
            class="w-full"
          />
        </div>
        <div class="field">
          <label for="lb-tags">Tags</label>
          <MultiSelect
            v-model="meta.tag_ids"
            input-id="lb-tags"
            :options="tags"
            option-label="name"
            option-value="id"
            display="chip"
            filter
            placeholder="Tags auswählen"
            class="w-full"
          />
        </div>
      </template>
      <template #settings>
        <div class="field-checkbox">
          <Checkbox v-model="meta.is_public" input-id="lb-public" binary />
          <label for="lb-public">
            <strong>Zum Export freigeben</strong>
            <span>Andere JF-Manager-Installationen dürfen den Baustein importieren.</span>
          </label>
        </div>
      </template>
    </BlockFormFields>

    <div class="form-actions">
      <Button type="button" label="Abbrechen" severity="secondary" outlined @click="emit('cancel')" />
      <Button type="submit" :label="currentBlockId ? 'Speichern' : 'Erstellen'" icon="pi pi-check" :loading="saving" />
    </div>
  </form>
</template>

<script setup lang="ts">
import { ref, watch, onMounted } from 'vue'
import Textarea from 'primevue/textarea'
import Select from 'primevue/select'
import MultiSelect from 'primevue/multiselect'
import Checkbox from 'primevue/checkbox'
import Button from 'primevue/button'
import { useToast } from 'primevue/usetoast'
import { storeToRefs } from 'pinia'
import BlockFormFields from './BlockFormFields.vue'
import { useLibraryStore } from '@/stores/library'
import type { BlockFormValue, LibraryBlockCreate, LibraryBlockDetail } from '@/types/training'

interface Props {
  initialData?: LibraryBlockDetail | null
  /** New block: title taken over from the library search. */
  initialTitle?: string
}

const props = defineProps<Props>()
const emit = defineEmits<{
  success: [blockId: number]
  cancel: []
}>()

const libraryStore = useLibraryStore()
const { categories, tags, saving } = storeToRefs(libraryStore)
const toast = useToast()
const submitted = ref(false)
const currentBlockId = ref<number | null>(props.initialData?.id ?? null)

const content = ref<BlockFormValue>({ ...emptyContent(), title: props.initialTitle ?? '' })
const meta = ref({ description: '', category_id: null as number | null, tag_ids: [] as number[], is_public: false })

function emptyContent(): BlockFormValue {
  return {
    title: '', content: '', duration_minutes: 15, color: '', nextcloud_folder_url: '',
    learning_objective: '', safety_notes: '', materials: [],
  }
}

function populate(data: LibraryBlockDetail) {
  currentBlockId.value = data.id
  content.value = {
    title: data.title,
    content: data.content ?? '',
    duration_minutes: data.default_duration_minutes ?? 15,
    color: data.color ?? '',
    nextcloud_folder_url: data.nextcloud_folder_url ?? '',
    learning_objective: data.learning_objective ?? '',
    safety_notes: data.safety_notes ?? '',
    materials: (data.materials ?? []).map((m) => ({ ...m })),
  }
  meta.value = {
    description: data.description ?? '',
    category_id: data.category?.id ?? null,
    tag_ids: data.tags.map((t) => t.id),
    is_public: data.is_public,
  }
}

function payload(): LibraryBlockCreate {
  const { duration_minutes, materials, ...rest } = content.value
  return {
    ...rest,
    ...meta.value,
    default_duration_minutes: duration_minutes,
    materials: materials.filter((m) => m.item || m.label.trim()),
  }
}

onMounted(async () => {
  await Promise.all([libraryStore.fetchCategories(), libraryStore.fetchTags()])
})

watch(() => props.initialData, (data) => { if (data) populate(data) }, { immediate: true })

async function submit() {
  submitted.value = true
  if (!content.value.title.trim()) return
  try {
    if (currentBlockId.value) {
      await libraryStore.updateBlock(currentBlockId.value, payload())
      emit('success', currentBlockId.value)
      return
    }
    const block = await libraryStore.createBlock(payload())
    if (!block) return
    currentBlockId.value = block.id
    emit('success', block.id)
  } catch {
    toast.add({
      severity: 'error',
      summary: 'Fehler beim Speichern',
      detail: libraryStore.error ?? 'Bitte überprüfe deine Eingaben und versuche es erneut.',
      life: 6000,
    })
  }
}
</script>

<style scoped>
.library-block-form { display: flex; flex-direction: column; gap: var(--jf-space-3); }
.field { display: flex; flex-direction: column; gap: 0.35rem; min-width: 0; }
.field > label { font-size: var(--jf-text-sm); font-weight: var(--jf-weight-medium); color: var(--jf-color-text-muted); }
.field-hint { color: var(--jf-color-text-muted); font-size: var(--jf-text-xs); }
.field-checkbox {
  display: flex;
  align-items: flex-start;
  gap: var(--jf-space-1);
  padding: var(--jf-space-1-5);
  border-radius: var(--jf-radius-md);
  background: var(--jf-color-ground);
}
.field-checkbox label { display: flex; flex-direction: column; gap: 0.125rem; cursor: pointer; }
.field-checkbox label span { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.form-actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--jf-space-1-5);
  padding-top: var(--jf-space-2);
  border-top: 1px solid var(--jf-color-border);
}
</style>
