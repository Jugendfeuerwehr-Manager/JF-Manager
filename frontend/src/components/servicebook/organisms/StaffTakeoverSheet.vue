<template>
  <PortalSheet title="Absagen übernehmen" subtitle="Betreuende, die abgesagt haben, werden als entschuldigt erfasst." title-id="staff-takeover-title" @close="emit('close')">
    <p v-if="loading" role="status" class="hint"><i class="pi pi-spin pi-spinner" aria-hidden="true"></i> Vorschau wird geladen …</p>
    <template v-else-if="done">
      <p role="status" class="ok"><i class="pi pi-check-circle" aria-hidden="true"></i> {{ done.applied === 1 ? 'Eine Person' : `${done.applied} Personen` }} als entschuldigt übernommen.</p>
      <Button label="Fertig" @click="emit('close')" />
    </template>
    <template v-else-if="preview">
      <ul v-if="preview.apply.length" class="people" aria-label="Werden als entschuldigt erfasst">
        <li v-for="person in preview.apply" :key="person.user_id">{{ person.name }}</li>
      </ul>
      <p v-else class="hint">Keine Absagen ohne erfasste Anwesenheit.</p>
      <ul v-if="preview.skipped.length" class="skipped" aria-label="Nicht betroffen">
        <li v-for="person in preview.skipped" :key="person.user_id"><strong>{{ person.name }}</strong> {{ person.reason === 'has_attendance' ? 'ist bereits erfasst und bleibt unverändert.' : 'ist als Teilnehmende/r erfasst.' }}</li>
      </ul>
    </template>
    <p v-if="error" role="alert" class="error"><i class="pi pi-exclamation-triangle" aria-hidden="true"></i> {{ error }}</p>
    <div v-if="!done && !loading" class="actions">
      <Button label="Abbrechen" severity="secondary" outlined @click="emit('close')" />
      <Button :label="`${preview?.apply.length ?? 0} übernehmen`" :loading="saving" :disabled="!preview?.apply.length" @click="confirm" />
    </div>
  </PortalSheet>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import Button from 'primevue/button'
import PortalSheet from '@/components/portal/PortalSheet.vue'
import { useServiceRegistrationsStore } from '@/stores/serviceRegistrations'
import type { ApplyExcusedStaff } from '@/types/servicebook'
import { getApiErrorMessage } from '@/utils/apiError'

const props = defineProps<{ serviceId: number }>()
const emit = defineEmits<{ close: [], applied: [] }>()
const store = useServiceRegistrationsStore()

const loading = ref(true)
const saving = ref(false)
const error = ref('')
const preview = ref<ApplyExcusedStaff | null>(null)
const done = ref<ApplyExcusedStaff | null>(null)

onMounted(async () => {
  try {
    preview.value = await store.applyExcusedStaff(props.serviceId, true)
  } catch (err) {
    error.value = getApiErrorMessage(err, 'Die Vorschau konnte nicht geladen werden.')
  } finally {
    loading.value = false
  }
})

async function confirm() {
  saving.value = true
  error.value = ''
  try {
    done.value = await store.applyExcusedStaff(props.serviceId, false)
    emit('applied')
  } catch (err) {
    error.value = getApiErrorMessage(err, 'Die Übernahme ist fehlgeschlagen. Bitte erneut versuchen.')
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
.hint { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.ok { margin: 0; font-weight: var(--jf-weight-semibold); }
.error { margin: 0; color: var(--p-red-800); }
.app-dark .error { color: var(--p-red-300); }
.people, .skipped { display: grid; gap: var(--jf-space-0-5); margin: 0; padding: 0; list-style: none; }
.people li { padding: var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); font-weight: var(--jf-weight-semibold); overflow-wrap: anywhere; }
.skipped { font-size: var(--jf-text-sm); }
.actions { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--jf-space-1); }
.actions :deep(.p-button) { min-height: 48px; }
</style>
