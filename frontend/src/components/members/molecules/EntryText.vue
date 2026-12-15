<template>
  <div class="entry-text">
    <template v-if="!entry.concealed">
      <SafeHtml v-if="entry.notes" class="entry-text__body" :html="entry.notes" />
      <p v-else class="entry-text__empty"><i class="pi pi-info-circle" aria-hidden="true"></i>Keine Bemerkungen</p>
    </template>

    <template v-else-if="revealed !== undefined">
      <SafeHtml v-if="revealed" class="entry-text__body" :html="revealed" />
      <p v-else class="entry-text__empty">Kein Text hinterlegt.</p>
      <div class="entry-text__footer">
        <span class="entry-text__hint">Einblenden wurde protokolliert</span>
        <Button label="Ausblenden" icon="pi pi-eye-slash" severity="secondary" text size="small" @click="eventsStore.forgetText(entry.id)" />
      </div>
    </template>

    <div v-else class="entry-text__concealed">
      <i class="pi pi-lock" aria-hidden="true"></i>
      <span class="entry-text__hint">{{ entry.has_text ? 'Verschlüsselt · Einblenden wird protokolliert' : 'Kein Text hinterlegt' }}</span>
      <Button
        v-if="entry.has_text"
        label="Einblenden"
        icon="pi pi-eye"
        severity="secondary"
        outlined
        size="small"
        :aria-label="`Text vom ${dateLabel} einblenden`"
        :loading="eventsStore.revealing === entry.id"
        @click="eventsStore.revealText(entry.id)"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import Button from 'primevue/button'
import SafeHtml from '@/components/common/SafeHtml.vue'
import { useEventsStore } from '@/stores/events'
import type { Event } from '@/types/events'

interface Props {
  entry: Event
}

const props = defineProps<Props>()
const eventsStore = useEventsStore()
const revealed = computed(() => eventsStore.revealedTexts[props.entry.id])
const dateLabel = computed(() => new Date(props.entry.datetime).toLocaleDateString('de-DE'))
</script>

<style scoped>
.entry-text { display: flex; flex-direction: column; gap: var(--jf-space-1, 0.5rem); }
.entry-text__body { overflow-wrap: anywhere; line-height: 1.55; }
.entry-text__body :deep(p) { margin: 0 0 0.5rem; }
.entry-text__body :deep(p:last-child) { margin-bottom: 0; }
.entry-text__body :deep(ul), .entry-text__body :deep(ol) { margin: 0 0 0.5rem; padding-left: 1.25rem; }
.entry-text__empty { display: flex; align-items: center; gap: 0.4rem; margin: 0; color: var(--p-text-muted-color); font-size: 0.9rem; }
.entry-text__concealed { display: flex; flex-wrap: wrap; align-items: center; gap: 0.6rem; padding: 0.6rem 0.75rem; border-radius: var(--p-border-radius-md, 8px); background: var(--p-content-hover-background); }
.entry-text__concealed > .pi { color: var(--p-text-muted-color); }
.entry-text__concealed .entry-text__hint { flex: 1; min-width: 10rem; }
.entry-text__hint { font-size: 0.85rem; color: var(--p-text-muted-color); }
.entry-text__footer { display: flex; align-items: center; justify-content: space-between; gap: 0.5rem; }
</style>
