<template>
  <div class="library-edit">
    <header class="library-edit__bar">
      <RouterLink :to="backTarget" class="library-edit__back">
        <i class="pi pi-arrow-left" aria-hidden="true"></i>
        {{ blockId ? 'Zurück zum Baustein' : 'Zurück zur Bibliothek' }}
      </RouterLink>
      <h1 class="library-edit__title">{{ heading }}</h1>
    </header>

    <Message v-if="!canManage" severity="warn" :closable="false">
      Für das Bearbeiten der Bibliothek fehlt dir das Recht „Gemeinsame Bibliothek pflegen“.
    </Message>
    <div v-else-if="loading" class="library-edit__state" role="status">
      <ProgressSpinner style="width: 2.5rem; height: 2.5rem" aria-label="Baustein wird geladen" />
    </div>
    <Message v-else-if="error" severity="error" :closable="false">{{ error }}</Message>
    <section v-else class="library-edit__card">
      <LibraryBlockForm
        :key="block?.id ?? 'new'"
        :initial-data="block"
        :initial-title="initialTitle"
        @success="onSaved"
        @cancel="router.push(backTarget)"
      />
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import Message from 'primevue/message'
import ProgressSpinner from 'primevue/progressspinner'
import { useToast } from 'primevue/usetoast'
import LibraryBlockForm from '@/components/training/molecules/LibraryBlockForm.vue'
import { useAuthStore } from '@/stores/auth'
import { useLibraryStore } from '@/stores/library'
import { getApiErrorMessage } from '@/utils/apiError'
import type { LibraryBlockDetail } from '@/types/training'

const props = withDefaults(defineProps<{ blockId?: number | null; initialTitle?: string }>(), {
  blockId: null,
  initialTitle: '',
})

const router = useRouter()
const toast = useToast()
const auth = useAuthStore()
const libraryStore = useLibraryStore()

const canManage = computed(() => auth.hasPerm('training.can_manage_library'))
const block = ref<LibraryBlockDetail | null>(null)
const loading = ref(false)
const error = ref<string | null>(null)

const heading = computed(() => (props.blockId ? block.value?.title ?? 'Baustein bearbeiten' : 'Neuer Baustein'))
const backTarget = computed(() =>
  props.blockId ? { name: 'training-library', query: { block: String(props.blockId) } } : { name: 'training-library' },
)

async function load(id: number) {
  loading.value = true
  error.value = null
  try {
    block.value = await libraryStore.fetchBlock(id)
  } catch (e) {
    error.value = getApiErrorMessage(e, 'Baustein konnte nicht geladen werden')
  } finally {
    loading.value = false
  }
}

watch(() => props.blockId, (id) => {
  block.value = null
  if (id) void load(id)
}, { immediate: true })

function onSaved(id: number) {
  toast.add({ severity: 'success', summary: 'Gespeichert', life: 3000 })
  // A new block stays in the form so images can be added right away.
  if (!props.blockId) {
    void router.replace({ name: 'training-library-edit', params: { id } })
  }
}
</script>

<style scoped>
.library-edit {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-2);
  max-width: 1360px;
  margin: 0 auto;
  padding: var(--jf-space-3) var(--jf-space-3) var(--jf-space-5);
  box-sizing: border-box;
}
.library-edit__bar { display: flex; flex-direction: column; gap: var(--jf-space-0-5); }
.library-edit__back { display: inline-flex; align-items: center; gap: var(--jf-space-1); min-height: var(--jf-touch-target); color: var(--jf-color-text-muted); text-decoration: none; }
.library-edit__back:hover { color: var(--jf-color-text); }
.library-edit__title { margin: 0; font-size: var(--jf-text-2xl); font-weight: var(--jf-weight-bold); }
.library-edit__state { display: flex; justify-content: center; padding: var(--jf-space-5); }
.library-edit__card { padding: var(--jf-space-3); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
@media (max-width: 640px) {
  .library-edit { padding: var(--jf-space-2); }
  .library-edit__card { padding: var(--jf-space-2); }
}
</style>
