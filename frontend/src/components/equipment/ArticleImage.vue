<template>
  <span class="article-image" :class="`article-image--${size}`">
    <img v-if="url" :src="url" :alt="alt" />
    <i v-else class="pi pi-image" aria-hidden="true"></i>
  </span>
</template>

<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'
import { equipmentApi } from '@/api/equipment'

/** Artikelbild (geschützter Anhang): lädt das Bild mit Anmeldung und zeigt es als lokale Adresse. */
const props = withDefaults(defineProps<{ articleId: number; imageId?: number | null; alt?: string; size?: 'sm' | 'md' }>(), {
  imageId: null,
  alt: '',
  size: 'md',
})
const url = ref('')

function release() {
  if (url.value) URL.revokeObjectURL(url.value)
  url.value = ''
}

watch(
  () => [props.articleId, props.imageId] as const,
  async ([articleId, imageId]) => {
    release()
    if (!imageId) return
    try {
      const { data } = await equipmentApi.articleImage(articleId, imageId)
      if (props.imageId === imageId) url.value = URL.createObjectURL(data)
    } catch {
      url.value = '' // Bild fehlt oder keine Berechtigung: Platzhalter
    }
  },
  { immediate: true }
)
onBeforeUnmount(release)
</script>

<style scoped>
.article-image { flex: none; display: inline-flex; align-items: center; justify-content: center; overflow: hidden; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); background: var(--jf-color-ground); color: var(--jf-color-text-muted); }
.article-image--sm { width: 3rem; height: 3rem; }
.article-image--md { width: 6rem; height: 6rem; }
.article-image img { width: 100%; height: 100%; object-fit: contain; background: var(--jf-color-card); }
</style>
