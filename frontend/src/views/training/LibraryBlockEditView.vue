<template>
  <AppPage class="library-edit">
    <OverviewHeader
      :title="heading"
      :back-to="backTarget"
      :back-label="blockId ? 'Zurück zum Baustein' : 'Zurück zur Bibliothek'"
    />

    <div v-if="loading" class="library-edit__state" role="status">
      <ProgressSpinner style="width: 2.5rem; height: 2.5rem" aria-label="Baustein wird geladen" />
    </div>
    <Message v-else-if="error" severity="error" :closable="false">{{ error }}</Message>
    <Message v-else-if="block && !block.can_edit" severity="warn" :closable="false">
      Diesen Baustein dürfen nur die Bibliotheksredaktion und die Person ändern, die ihn angelegt hat.
    </Message>
    <section v-else class="library-edit__card">
      <LibraryBlockForm
        :key="block?.id ?? 'new'"
        :initial-data="block"
        :initial-title="initialTitle"
        @success="onSaved"
        @cancel="router.push(backTarget)"
      />
    </section>
  </AppPage>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import Message from 'primevue/message'
import ProgressSpinner from 'primevue/progressspinner'
import AppPage from '@/components/layout/AppPage.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import { useToast } from 'primevue/usetoast'
import LibraryBlockForm from '@/components/training/molecules/LibraryBlockForm.vue'
import { useLibraryStore } from '@/stores/library'
import { getApiErrorMessage } from '@/utils/apiError'
import type { LibraryBlockDetail } from '@/types/training'

const props = withDefaults(defineProps<{ blockId?: number | null; initialTitle?: string }>(), {
  blockId: null,
  initialTitle: '',
})

const router = useRouter()
const toast = useToast()
const libraryStore = useLibraryStore()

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
.library-edit__state { display: flex; justify-content: center; padding: var(--jf-space-5); }
.library-edit__card { padding: var(--jf-space-3); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
@media (max-width: 640px) {
  .library-edit__card { padding: var(--jf-space-2); }
}
</style>
