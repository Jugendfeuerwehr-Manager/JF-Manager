<template>
  <AppDialog :visible="visible" header="Artikel wählen" :style="{ width: 'min(32rem, 96vw)' }" position="top" @update:visible="v => !v && emit('close')">
    <label class="picker__search">
      <span class="sr-only">Artikel suchen</span>
      <i class="pi pi-search" aria-hidden="true"></i>
      <input ref="input" v-model="search" type="search" placeholder="Name, Kategorie oder Code" @input="queue" />
    </label>
    <p v-if="!search.trim()" class="picker__hint">Tippe einen Teil des Namens, um Artikel der Abteilung zu finden.</p>
    <p v-else-if="!loading && !results.length" class="picker__hint">Kein Artikel gefunden.</p>
    <ul class="picker__list">
      <li v-for="article in results" :key="article.item">
        <button type="button" @click="emit('pick', article)">
          <span>{{ article.name }}</span>
          <small>{{ article.category_name }}{{ article.is_variant_parent ? ` · ${article.variants.length} Größen` : '' }}</small>
        </button>
      </li>
    </ul>
  </AppDialog>
</template>

<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'
import AppDialog from '@/components/common/AppDialog.vue'
import { useStocktakingStore } from '@/stores/stocktaking'
import type { CatalogArticle } from '@/types/stocktaking'

interface Props {
  visible: boolean
}
const props = defineProps<Props>()
const emit = defineEmits<{ pick: [article: CatalogArticle]; close: [] }>()

const store = useStocktakingStore()
const search = ref('')
const results = ref<CatalogArticle[]>([])
const loading = ref(false)
const input = ref<HTMLInputElement | null>(null)
let timer: ReturnType<typeof setTimeout> | undefined

watch(() => props.visible, async (open) => {
  if (!open) return
  search.value = ''
  results.value = []
  await nextTick()
  input.value?.focus()
})

function queue() {
  clearTimeout(timer)
  timer = setTimeout(async () => {
    loading.value = true
    results.value = await store.searchCatalog(search.value)
    loading.value = false
  }, 250)
}
</script>

<style scoped>
.picker__search {
  display: flex;
  align-items: center;
  gap: var(--jf-space-1);
  border: 1px solid var(--p-surface-400);
  border-radius: var(--jf-radius-md);
  padding: 0 var(--jf-space-1-5);
  min-height: var(--jf-touch-target);
}
.picker__search input { font: inherit; border: 0; outline: none; flex: 1; min-width: 0; background: transparent; color: inherit; }
.picker__hint { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.picker__list { list-style: none; margin: var(--jf-space-1) 0 0; padding: 0; display: flex; flex-direction: column; gap: var(--jf-space-0-5); }
.picker__list button {
  width: 100%;
  font: inherit;
  text-align: left;
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: var(--jf-space-1) var(--jf-space-1-5);
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-md);
  background: var(--jf-color-card);
  color: var(--jf-color-text);
  cursor: pointer;
  min-height: var(--jf-touch-target);
}
.picker__list button:hover { background: var(--jf-color-ground); }
.picker__list small { color: var(--jf-color-text-muted); }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
</style>
