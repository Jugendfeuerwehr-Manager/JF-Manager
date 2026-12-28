<template>
  <section class="scanner" aria-label="Code scannen">
    <header class="scanner-head">
      <h2>Code scannen</h2>
      <Button label="Zurück zur Suche" text severity="secondary" autofocus @click="emit('cancel')" />
    </header>
    <div class="scanner-view">
      <video ref="video" muted playsinline aria-label="Kamerabild"></video>
      <span v-if="scanner.active.value" class="scanner-frame" aria-hidden="true"></span>
    </div>
    <Message v-if="scanner.error.value" severity="warn" :closable="false">{{ scanner.error.value }}</Message>
    <p class="scanner-hint" role="status">{{ hint }}</p>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import Button from 'primevue/button'
import Message from 'primevue/message'
import { useBarcodeScanner } from '@/composables/useBarcodeScanner'

const props = defineProps<{ searching: boolean }>()
const emit = defineEmits<{ code: [code: string]; cancel: [] }>()

const video = ref<HTMLVideoElement | null>(null)
const scanner = useBarcodeScanner(video, (code) => {
  scanner.stop()
  emit('code', code)
})
const hint = computed(() => {
  if (props.searching) return 'Code gelesen, Eintrag wird gesucht …'
  if (scanner.error.value) return ''
  return scanner.active.value ? 'Halte den Barcode oder QR-Code in den Rahmen.' : 'Kamera wird gestartet …'
})

onMounted(() => void scanner.start())
</script>

<style scoped>
.scanner { display: flex; flex: 1; flex-direction: column; gap: var(--jf-space-1-5); min-height: 0; padding: var(--jf-space-1) var(--jf-space-2) var(--jf-space-2); }
.scanner-head { display: flex; align-items: center; justify-content: space-between; gap: var(--jf-space-1); }
.scanner-head h2 { margin: 0; font-size: var(--jf-text-lg); }
.scanner-head :deep(.p-button) { min-height: var(--jf-touch-target); }
.scanner-view { position: relative; flex: 1; min-height: 0; overflow: hidden; border-radius: var(--jf-radius-lg); background: var(--p-surface-900); }
.scanner-view video { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
.scanner-frame { position: absolute; top: 50%; left: 50%; width: min(78%, 340px); aspect-ratio: 3 / 2; transform: translate(-50%, -50%); border: 3px solid var(--p-surface-0); border-radius: var(--jf-radius-lg); box-shadow: 0 0 0 999px color-mix(in srgb, var(--p-surface-950) 35%, transparent); }
.scanner-hint { min-height: 1.5em; margin: 0; color: var(--jf-color-text-muted); text-align: center; }
</style>
