<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import Button from 'primevue/button'
import Message from 'primevue/message'
import PortalEmptyCard from '@/components/portal/PortalEmptyCard.vue'
import SafeHtml from '@/components/common/SafeHtml.vue'
import { usePortalStore } from '@/stores/portal'
import { usePortalFeedbackStore } from '@/stores/portalFeedback'

const route = useRoute()
const portal = usePortalStore()
const store = usePortalFeedbackStore()

const forName = computed(() => {
  const person = portal.selectedPerson
  return person ? (person.relation === 'self' ? 'dich' : person.first_name) : ''
})
const dateFormat = new Intl.DateTimeFormat('de-DE', { weekday: 'short', day: '2-digit', month: '2-digit', year: 'numeric' })
const day = (iso: string) => dateFormat.format(new Date(iso))

function load() {
  if (portal.selectedPersonId) void store.load(portal.selectedPersonId)
}

onMounted(async () => {
  if (!portal.me) await portal.fetchMe()
  // Links from mails and notifications name the person (?person=<id>).
  const requested = Number(route.query.person)
  if (requested) portal.selectPerson(requested)
  load()
})
watch(() => portal.selectedPersonId, load)
// Texts of children stay on the device no longer than the page is open.
onBeforeUnmount(() => store.clear())
</script>

<template>
  <div class="portal-feedback">
    <div class="heading">
      <h1>Rückmeldungen</h1>
      <span v-if="forName" class="for">für {{ forName }}</span>
    </div>

    <Message v-if="store.error" severity="error" :closable="false">
      <div class="error-row">
        <span>{{ store.error }}</span>
        <Button label="Erneut versuchen" size="small" severity="secondary" @click="load" />
      </div>
    </Message>

    <p v-if="store.loading && !store.entries.length" class="muted" role="status">Rückmeldungen werden geladen …</p>

    <PortalEmptyCard v-else-if="!store.error && !store.entries.length" icon="pi pi-comment" title="Noch keine Rückmeldungen">
      Wenn das Team eine Rückmeldung oder einen Eintrag für dich sichtbar macht, erscheint er hier.
    </PortalEmptyCard>

    <ul v-else class="list" aria-label="Rückmeldungen">
      <li v-for="entry in store.entries" :key="entry.id" class="card">
        <div class="card__head">
          <span class="card__date">{{ day(entry.service?.date ?? entry.date) }}</span>
          <span v-if="entry.service?.topic" class="card__topic">· {{ entry.service.topic }}</span>
          <span v-else-if="entry.type" class="card__topic">· {{ entry.type }}</span>
        </div>
        <SafeHtml class="card__text" :html="entry.text" />
        <span class="card__by">{{ entry.author }}{{ entry.edited ? ' · bearbeitet' : '' }}</span>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.portal-feedback { display: flex; flex-direction: column; gap: 12px; }
.heading { display: flex; align-items: baseline; justify-content: space-between; margin-top: 4px; }
h1 { margin: 0; font-size: 18px; font-weight: 700; }
.for, .muted { font-size: 13px; color: var(--p-text-muted-color); }
.error-row { display: flex; flex-wrap: wrap; gap: 0.75rem; align-items: center; }
.list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 12px; }
.card { display: flex; flex-direction: column; gap: 8px; padding: 14px; border: 1px solid var(--p-content-border-color); border-radius: 14px; background: var(--p-content-background); }
.card__head { display: flex; flex-wrap: wrap; gap: 4px; font-size: 13px; }
.card__date { font-weight: 700; }
.card__topic { color: var(--p-text-muted-color); }
.card__text { font-size: 15px; line-height: 1.55; overflow-wrap: anywhere; }
.card__text :deep(p) { margin: 0 0 6px; }
.card__text :deep(p:last-child) { margin-bottom: 0; }
.card__text :deep(ul), .card__text :deep(ol) { margin: 0 0 6px; padding-left: 20px; }
.card__by { font-size: 12px; color: var(--p-text-muted-color); }
</style>
