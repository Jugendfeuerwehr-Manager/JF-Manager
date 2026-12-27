<template>
  <div>
    <WorkspaceHeader title="Einstellungen der Teilnahme" :back-to="participation" back-label="Teilnahme" :eyebrow="session?.title" />
    <div class="settings-page">
      <ParticipationSettings :session-id="sessionId" :readonly="session?.can_manage_plan === false" :section="section" @saved="onSaved" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted } from 'vue'
import { onBeforeRouteLeave, onBeforeRouteUpdate, useRouter } from 'vue-router'
import { useToast } from 'primevue/usetoast'
import WorkspaceHeader from '@/components/common/WorkspaceHeader.vue'
import ParticipationSettings from '@/components/participation/ParticipationSettings.vue'
import type { SettingsKey } from '@/components/participation/participationSummary'
import { useParticipationStore } from '@/stores/participation'
import { useTrainingStore } from '@/stores/training'
import { askConfirmation } from '@/utils/confirmation'

const props = defineProps<{ sessionId: number, section?: SettingsKey }>()
const router = useRouter()
const toast = useToast()
const store = useParticipationStore()
const trainingStore = useTrainingStore()

const session = computed(() => (trainingStore.currentSession?.id === props.sessionId ? trainingStore.currentSession : null))
const participation = computed(() => ({ name: 'training-participation', params: { id: props.sessionId } }))

function onSaved() {
  toast.add({ severity: 'success', summary: 'Einstellungen gespeichert', life: 3000 })
  // Back to the entry this page was opened from, so that "back" does not lead here again.
  const target = router.resolve(participation.value).fullPath
  if (window.history.state?.back === target) router.back()
  else void router.replace(participation.value)
}

async function confirmLeave() {
  if (!store.dirty) return true
  const leave = await askConfirmation({
    header: 'Änderungen verwerfen?',
    message: 'Die Einstellungen der Teilnahme sind noch nicht gespeichert.',
    acceptLabel: 'Verwerfen',
    rejectLabel: 'Weiter bearbeiten',
    danger: true,
  })
  if (leave) store.discard()
  return leave
}
onBeforeRouteLeave(confirmLeave)
onBeforeRouteUpdate(confirmLeave)

function beforeUnload(event: BeforeUnloadEvent) {
  if (store.dirty) event.preventDefault()
}
onMounted(() => {
  window.addEventListener('beforeunload', beforeUnload)
  // Opened directly: title and rights of the exercise are still missing.
  if (!session.value) void trainingStore.fetchSession(props.sessionId).catch(() => undefined)
})
onBeforeUnmount(() => window.removeEventListener('beforeunload', beforeUnload))
</script>

<style scoped>
.settings-page { --participation-bottom: 0px; max-width: var(--jf-page-max-width); margin: 0 auto; padding: var(--jf-space-3); }
@media (max-width: 1023.98px) { .settings-page { --participation-bottom: calc(61px + env(safe-area-inset-bottom, 0px)); padding: var(--jf-space-2); } }
</style>
