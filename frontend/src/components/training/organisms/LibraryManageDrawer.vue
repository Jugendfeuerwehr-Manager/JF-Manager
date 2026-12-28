<template>
  <AppDrawer
    :visible="visible"
    position="right"
    header="Bibliothek verwalten"
    class="library-manage"
    @update:visible="emit('update:visible', $event)"
  >
    <div class="library-manage__body">
      <section class="library-manage__section" aria-labelledby="manage-categories">
        <div class="library-manage__row">
          <h2 id="manage-categories">Kategorien</h2>
          <Button label="Kategorie" icon="pi pi-plus" size="small" outlined @click="openCategory(null)" />
        </div>
        <ul v-if="categories.length" class="library-manage__list">
          <li v-for="category in categories" :key="category.id">
            <span class="library-manage__swatch" :style="swatch(category.color)" aria-hidden="true"></span>
            <i v-if="category.icon" :class="['pi', category.icon]" aria-hidden="true"></i>
            <span class="library-manage__name">{{ category.name }}</span>
            <Button icon="pi pi-pencil" text rounded size="small" :aria-label="`${category.name} bearbeiten`" @click="openCategory(category)" />
            <Button icon="pi pi-trash" text rounded size="small" severity="danger" :aria-label="`${category.name} löschen`" @click="removeCategory(category)" />
          </li>
        </ul>
        <p v-else class="library-manage__hint">Noch keine Kategorien.</p>
        <p class="library-manage__hint">Kategorien und Tags gelten für alle Abteilungen.</p>
      </section>

      <section class="library-manage__section" aria-labelledby="manage-tags">
        <h2 id="manage-tags">Tags</h2>
        <form class="library-manage__add" @submit.prevent="addTag">
          <label for="manage-new-tag" class="sr-only">Neuer Tag</label>
          <InputText id="manage-new-tag" v-model="newTag" placeholder="Neuer Tag …" class="library-manage__add-input" />
          <Button type="submit" label="Hinzufügen" :loading="savingTag" :disabled="!newTag.trim()" />
        </form>
        <div class="library-manage__tags">
          <span v-for="tag in tags" :key="tag.id" class="library-manage__tag">
            {{ tag.name }}
            <Button icon="pi pi-times" text rounded size="small" :aria-label="`Tag ${tag.name} löschen`" @click="removeTag(tag)" />
          </span>
          <span v-if="!tags.length" class="library-manage__hint">Noch keine Tags.</span>
        </div>
      </section>

      <section class="library-manage__section" aria-labelledby="manage-exchange">
        <h2 id="manage-exchange">Austausch mit anderen Installationen</h2>
        <p class="library-manage__hint">Freigegebene Bausteine als Paket exportieren oder ein Paket einer anderen Jugendfeuerwehr importieren.</p>
        <Button label="Import / Export" icon="pi pi-file-export" outlined @click="showExchange = true" />
      </section>
    </div>

    <AppDialog
      kind="short"
      v-model:visible="showCategory"
      :header="editing ? 'Kategorie bearbeiten' : 'Neue Kategorie'"
      :style="{ width: '420px' }"
    >
      <form id="category-form" class="library-manage__form" @submit.prevent="saveCategory">
        <div class="field">
          <label for="category-name">Name</label>
          <InputText id="category-name" v-model="categoryForm.name" autofocus />
        </div>
        <div class="field">
          <label for="category-color">Farbe</label>
          <input id="category-color" v-model="categoryForm.color" type="color" class="library-manage__color" />
        </div>
        <div class="field">
          <label for="category-icon">Icon (PrimeIcons, z. B. pi-bolt)</label>
          <InputText id="category-icon" v-model="categoryForm.icon" placeholder="pi-bolt" />
        </div>
      </form>
      <template #footer>
        <Button label="Abbrechen" severity="secondary" outlined @click="showCategory = false" />
        <Button type="submit" form="category-form" label="Speichern" icon="pi pi-check" :loading="savingCategory" :disabled="!categoryForm.name.trim()" />
      </template>
    </AppDialog>

    <LibraryImportExportDialog v-model:visible="showExchange" @imported="emit('changed')" />
  </AppDrawer>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { storeToRefs } from 'pinia'
import AppDrawer from '@/components/common/AppDrawer.vue'
import AppDialog from '@/components/common/AppDialog.vue'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import { useConfirm } from 'primevue/useconfirm'
import { useToast } from 'primevue/usetoast'
import LibraryImportExportDialog from './LibraryImportExportDialog.vue'
import { safeBlockColor } from '../utils/blockColor'
import { useLibraryStore } from '@/stores/library'
import { surface } from '@/theme/palette'
import { getApiErrorMessage } from '@/utils/apiError'
import type { LibraryBlockCategory, LibraryBlockTag } from '@/types/training'

defineProps<{ visible: boolean }>()
const emit = defineEmits<{ 'update:visible': [value: boolean]; changed: [] }>()

const libraryStore = useLibraryStore()
const { categories, tags } = storeToRefs(libraryStore)
const confirm = useConfirm()
const toast = useToast()

const showCategory = ref(false)
const showExchange = ref(false)
const editing = ref<LibraryBlockCategory | null>(null)
const categoryForm = ref({ name: '', color: surface[400] as string, icon: '' })
const savingCategory = ref(false)
const newTag = ref('')
const savingTag = ref(false)

function swatch(color: string) {
  const safe = safeBlockColor(color)
  return safe ? { background: safe } : {}
}

function openCategory(category: LibraryBlockCategory | null) {
  editing.value = category
  categoryForm.value = {
    name: category?.name ?? '',
    color: safeBlockColor(category?.color) ?? surface[400],
    icon: category?.icon ?? '',
  }
  showCategory.value = true
}

async function saveCategory() {
  if (!categoryForm.value.name.trim()) return
  savingCategory.value = true
  try {
    if (editing.value) await libraryStore.updateCategory(editing.value.id, categoryForm.value)
    else await libraryStore.createCategory(categoryForm.value)
    showCategory.value = false
    emit('changed')
  } catch (e) {
    toast.add({ severity: 'error', summary: getApiErrorMessage(e, 'Kategorie konnte nicht gespeichert werden'), life: 8000 })
  } finally {
    savingCategory.value = false
  }
}

function removeCategory(category: LibraryBlockCategory) {
  confirm.require({
    message: `Kategorie „${category.name}“ löschen? Bausteine bleiben erhalten und haben danach keine Kategorie.`,
    header: 'Kategorie löschen',
    icon: 'pi pi-exclamation-triangle',
    acceptLabel: 'Löschen',
    rejectLabel: 'Abbrechen',
    accept: async () => {
      try {
        await libraryStore.deleteCategory(category.id)
        emit('changed')
      } catch (e) {
        toast.add({ severity: 'error', summary: getApiErrorMessage(e, 'Kategorie konnte nicht gelöscht werden'), life: 8000 })
      }
    },
  })
}

async function addTag() {
  const name = newTag.value.trim()
  if (!name) return
  savingTag.value = true
  try {
    await libraryStore.createTag(name)
    newTag.value = ''
  } catch (e) {
    toast.add({ severity: 'error', summary: getApiErrorMessage(e, 'Tag konnte nicht angelegt werden'), life: 8000 })
  } finally {
    savingTag.value = false
  }
}

function removeTag(tag: LibraryBlockTag) {
  confirm.require({
    message: `Tag „${tag.name}“ löschen? Er wird von allen Bausteinen entfernt.`,
    header: 'Tag löschen',
    icon: 'pi pi-exclamation-triangle',
    acceptLabel: 'Löschen',
    rejectLabel: 'Abbrechen',
    accept: async () => {
      try {
        await libraryStore.deleteTag(tag.id)
        emit('changed')
      } catch (e) {
        toast.add({ severity: 'error', summary: getApiErrorMessage(e, 'Tag konnte nicht gelöscht werden'), life: 8000 })
      }
    },
  })
}
</script>

<style scoped>
.library-manage__body { display: flex; flex-direction: column; gap: var(--jf-space-4); }
.library-manage__section { display: flex; flex-direction: column; gap: var(--jf-space-1-5); }
.library-manage__section h2 { margin: 0; font-size: var(--jf-text-md); font-weight: var(--jf-weight-semibold); }
.library-manage__row { display: flex; justify-content: space-between; align-items: center; gap: var(--jf-space-1); }
.library-manage__list { margin: 0; padding: 0; list-style: none; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); }
.library-manage__list li { display: flex; align-items: center; gap: var(--jf-space-1); padding: var(--jf-space-0-5) var(--jf-space-1) var(--jf-space-0-5) var(--jf-space-1-5); }
.library-manage__list li + li { border-top: 1px solid var(--jf-color-border); }
.library-manage__swatch { width: 0.875rem; height: 0.875rem; border-radius: var(--jf-radius-sm); background: var(--jf-color-text-muted); }
.library-manage__name { flex: 1; }
.library-manage__hint { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.library-manage__add { display: flex; gap: var(--jf-space-1); }
.library-manage__add-input { flex: 1; min-width: 0; }
.library-manage__add :deep(.p-button) { flex-shrink: 0; }
.library-manage__tags { display: flex; flex-wrap: wrap; gap: var(--jf-space-0-5); }
.library-manage__tag { display: inline-flex; align-items: center; gap: 0.125rem; padding-left: var(--jf-space-1-5); border-radius: 999px; background: var(--jf-color-ground); }
.library-manage__form { display: flex; flex-direction: column; gap: var(--jf-space-2); }
.library-manage__color { width: 3rem; height: 2.25rem; border: none; background: none; cursor: pointer; }
.field { display: flex; flex-direction: column; gap: 0.35rem; }
.field > label { font-size: var(--jf-text-sm); font-weight: var(--jf-weight-medium); color: var(--jf-color-text-muted); }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
</style>

<style>
.library-manage.p-drawer { width: min(36rem, 100vw); }
</style>
