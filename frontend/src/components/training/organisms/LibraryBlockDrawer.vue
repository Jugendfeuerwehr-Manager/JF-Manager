<template>
  <AppDrawer
    :visible="blockId !== null"
    position="right"
    class="library-drawer"
    :header="block?.title ?? 'Baustein'"
    @update:visible="(open: boolean) => { if (!open) emit('close') }"
  >
    <div v-if="loading" class="library-drawer__state" role="status">
      <ProgressSpinner style="width: 2.5rem; height: 2.5rem" aria-label="Baustein wird geladen" />
    </div>
    <p v-else-if="error" class="library-drawer__state" role="alert">{{ error }}</p>

    <article v-else-if="block" class="library-drawer__body">
      <div v-if="block.can_edit || canDelete" class="library-drawer__actions">
        <RouterLink
          v-if="block.can_edit"
          :to="{ name: 'training-library-edit', params: { id: block.id } }"
          class="p-button p-button-outlined p-component library-drawer__link"
        >
          <i class="pi pi-pencil" aria-hidden="true"></i>
          <span>Bearbeiten</span>
        </RouterLink>
        <Button v-if="canDelete" label="Löschen" icon="pi pi-trash" severity="danger" text @click="confirmDelete" />
      </div>

      <header class="library-drawer__head">
        <div class="library-drawer__chips">
          <LibraryBlockCategoryBadge v-if="block.category" :category="block.category" />
          <span v-for="tag in block.tags" :key="tag.id" class="library-drawer__tag">{{ tag.name }}</span>
        </div>
        <p v-if="block.description" class="library-drawer__lead">{{ block.description }}</p>
      </header>

      <dl class="library-drawer__facts">
        <div><dt>Dauer</dt><dd>{{ formatDuration(block.default_duration_minutes) }}</dd></div>
        <div><dt>Verwendet</dt><dd>{{ block.usage_count }}×</dd></div>
        <div><dt>Zuletzt</dt><dd>{{ block.last_used_date ? formatLibraryDate(block.last_used_date) : '–' }}</dd></div>
        <div><dt>Export</dt><dd>{{ block.is_public ? 'freigegeben' : 'nicht freigegeben' }}</dd></div>
      </dl>

      <section v-if="safeContent" class="library-drawer__section" aria-labelledby="lib-content">
        <h2 id="lib-content">Inhalt</h2>
        <div class="library-drawer__content" v-html="safeContent"></div>
      </section>

      <section v-if="block.learning_objective || block.safety_notes" class="library-drawer__notes">
        <div v-if="block.learning_objective">
          <h2>Lernziel</h2>
          <p>{{ block.learning_objective }}</p>
        </div>
        <div v-if="block.safety_notes" class="library-drawer__safety">
          <h2>Sicherheitshinweise</h2>
          <p>{{ block.safety_notes }}</p>
        </div>
      </section>

      <section v-if="block.materials.length" class="library-drawer__section" aria-labelledby="lib-material">
        <h2 id="lib-material">Material</h2>
        <ul class="library-drawer__materials">
          <li v-for="(row, index) in block.materials" :key="row.id ?? index">
            <span class="library-drawer__qty">{{ row.quantity }} ×</span>
            <span class="library-drawer__material">{{ row.label }}</span>
            <span class="library-drawer__kind">{{ row.item ? 'Inventar' : 'Freitext' }}</span>
          </li>
        </ul>
        <p class="library-drawer__hint">Wird beim Einplanen als Materialbedarf übernommen.</p>
      </section>

      <section v-if="block.media.length || block.nextcloud_folder_url" class="library-drawer__section" aria-labelledby="lib-media">
        <div class="library-drawer__row">
          <h2 id="lib-media">Bilder</h2>
          <a v-if="safeFolderUrl" :href="safeFolderUrl" target="_blank" rel="noopener noreferrer">
            <i class="pi pi-external-link" aria-hidden="true"></i> Nextcloud-Ordner öffnen
          </a>
        </div>
        <div v-if="block.media.length" class="library-drawer__media">
          <a v-for="item in block.media" :key="item.id" :href="item.url" target="_blank" rel="noopener noreferrer">
            <img :src="item.url" :alt="item.original_filename" loading="lazy" />
          </a>
        </div>
      </section>

      <section class="library-drawer__section" aria-labelledby="lib-usage">
        <h2 id="lib-usage">Verwendungen</h2>
        <p v-if="!usages.length" class="library-drawer__hint">Noch in keiner Übung eingeplant.</p>
        <ol v-else class="library-drawer__usages">
          <li v-for="session in visibleUsages" :key="session.id">
            <span class="library-drawer__date">{{ formatLibraryDate(session.date) }}</span>
            <span>{{ session.title }}</span>
            <span class="library-drawer__groups">{{ session.groups.map((g) => g.name).join(', ') || 'alle Gruppen' }}</span>
          </li>
        </ol>
        <Button
          v-if="usages.length > USAGE_PREVIEW"
          :label="showAllUsages ? 'Weniger zeigen' : `Alle ${usages.length} Verwendungen zeigen`"
          text
          size="small"
          @click="showAllUsages = !showAllUsages"
        />
      </section>
    </article>
  </AppDrawer>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import AppDrawer from '@/components/common/AppDrawer.vue'
import Button from 'primevue/button'
import ProgressSpinner from 'primevue/progressspinner'
import { useConfirm } from 'primevue/useconfirm'
import { useToast } from 'primevue/usetoast'
import LibraryBlockCategoryBadge from '../atoms/LibraryBlockCategoryBadge.vue'
import { formatDuration } from '../utils/duration'
import { formatLibraryDate } from '../utils/libraryLabels'
import { useLibraryStore } from '@/stores/library'
import { sanitizeRichHtml } from '@/utils/htmlSafety'
import { getApiErrorMessage } from '@/utils/apiError'
import type { LibraryBlockDetail, LibraryBlockUsageSession } from '@/types/training'

const USAGE_PREVIEW = 5

const props = defineProps<{ blockId: number | null; canDelete: boolean }>()
const emit = defineEmits<{ close: []; deleted: [id: number] }>()

const libraryStore = useLibraryStore()
const confirm = useConfirm()
const toast = useToast()

const block = ref<LibraryBlockDetail | null>(null)
const usages = ref<LibraryBlockUsageSession[]>([])
const loading = ref(false)
const error = ref<string | null>(null)
const showAllUsages = ref(false)

const safeContent = computed(() => sanitizeRichHtml(block.value?.content))
const safeFolderUrl = computed(() => {
  const url = block.value?.nextcloud_folder_url ?? ''
  return /^https?:\/\//i.test(url) ? url : ''
})
const visibleUsages = computed(() => (showAllUsages.value ? usages.value : usages.value.slice(0, USAGE_PREVIEW)))

async function load(id: number) {
  loading.value = true
  error.value = null
  showAllUsages.value = false
  try {
    const [detail, sessions] = await Promise.all([libraryStore.fetchBlock(id), libraryStore.fetchUsages(id)])
    if (props.blockId !== id) return
    block.value = detail
    usages.value = sessions
  } catch (e) {
    if (props.blockId === id) error.value = getApiErrorMessage(e, 'Baustein konnte nicht geladen werden')
  } finally {
    if (props.blockId === id) loading.value = false
  }
}

watch(() => props.blockId, (id) => {
  if (id === null) return
  block.value = null
  void load(id)
}, { immediate: true })

function confirmDelete() {
  const current = block.value
  if (!current) return
  confirm.require({
    message: `Baustein „${current.title}“ wirklich löschen? Bereits geplante Übungen behalten ihre Kopie.`,
    header: 'Baustein löschen',
    icon: 'pi pi-exclamation-triangle',
    rejectLabel: 'Abbrechen',
    acceptLabel: 'Löschen',
    accept: async () => {
      try {
        await libraryStore.deleteBlock(current.id)
        toast.add({ severity: 'success', summary: 'Gelöscht', life: 3000 })
        emit('deleted', current.id)
      } catch (e) {
        toast.add({ severity: 'error', summary: getApiErrorMessage(e, 'Baustein konnte nicht gelöscht werden'), life: 8000 })
      }
    },
  })
}
</script>

<style scoped>
.library-drawer__state { display: flex; justify-content: center; padding: var(--jf-space-4); color: var(--jf-color-text-muted); }
.library-drawer__body { display: flex; flex-direction: column; gap: var(--jf-space-3); }
.library-drawer__actions { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.library-drawer__link { display: inline-flex; align-items: center; gap: var(--jf-space-1); text-decoration: none; }
.library-drawer__head { display: flex; flex-direction: column; gap: var(--jf-space-1); }
.library-drawer__chips { display: flex; flex-wrap: wrap; gap: var(--jf-space-0-5); align-items: center; }
.library-drawer__tag { padding: 0.125rem var(--jf-space-1); border-radius: var(--jf-radius-sm); background: var(--jf-color-ground); font-size: var(--jf-text-xs); }
.library-drawer__lead { margin: 0; font-size: var(--jf-text-md); line-height: var(--jf-leading-normal); }
.library-drawer__facts { display: grid; grid-template-columns: repeat(auto-fit, minmax(7.5rem, 1fr)); gap: var(--jf-space-1); margin: 0; }
.library-drawer__facts div { padding: var(--jf-space-1-5); border-radius: var(--jf-radius-md); background: var(--jf-color-ground); }
.library-drawer__facts dt { font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
.library-drawer__facts dd { margin: 0.125rem 0 0; font-weight: var(--jf-weight-bold); }
.library-drawer__section { display: flex; flex-direction: column; gap: var(--jf-space-1); }
.library-drawer h2 { margin: 0; font-size: var(--jf-text-md); font-weight: var(--jf-weight-semibold); }
.library-drawer__content { line-height: var(--jf-leading-normal); overflow-wrap: anywhere; }
.library-drawer__content :deep(img) { max-width: 100%; height: auto; border-radius: var(--jf-radius-md); }
.library-drawer__notes { display: grid; grid-template-columns: repeat(auto-fit, minmax(14rem, 1fr)); gap: var(--jf-space-2); }
.library-drawer__notes > div { display: flex; flex-direction: column; gap: var(--jf-space-0-5); padding: var(--jf-space-1-5); border-radius: var(--jf-radius-md); background: var(--jf-color-ground); }
.library-drawer__notes p { margin: 0; white-space: pre-line; }
.library-drawer__safety { background: var(--jf-color-warning-surface) !important; }
.library-drawer__materials, .library-drawer__usages { margin: 0; padding: 0; list-style: none; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); }
.library-drawer__materials li, .library-drawer__usages li { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1) var(--jf-space-2); padding: var(--jf-space-1) var(--jf-space-1-5); }
.library-drawer__materials li + li, .library-drawer__usages li + li { border-top: 1px solid var(--jf-color-border); }
.library-drawer__qty { min-width: 3rem; font-weight: var(--jf-weight-bold); }
.library-drawer__material { flex: 1; min-width: 8rem; }
.library-drawer__kind { font-size: var(--jf-text-xs); padding: 0.125rem var(--jf-space-1); border-radius: var(--jf-radius-sm); background: var(--jf-color-ground); }
.library-drawer__hint { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.library-drawer__row { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline; gap: var(--jf-space-1); }
.library-drawer__media { display: grid; grid-template-columns: repeat(auto-fill, minmax(8rem, 1fr)); gap: var(--jf-space-1); }
.library-drawer__media img { width: 100%; aspect-ratio: 4 / 3; object-fit: cover; border-radius: var(--jf-radius-md); }
.library-drawer__date { min-width: 6rem; font-weight: var(--jf-weight-semibold); }
.library-drawer__groups { margin-left: auto; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
</style>

<style>
.library-drawer.p-drawer { width: min(46rem, 100vw); }
</style>
