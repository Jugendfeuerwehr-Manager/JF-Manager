<template>
  <div class="participation-page">
    <TrainingSessionHeader :session-id="sessionId" :session="session" view="participation" @deleted="router.push('/training')" />
    <StateView v-if="failed" kind="error" :message="trainingStore.error ?? 'Die Übung konnte nicht geladen werden.'" @retry="load(sessionId)" />
    <ParticipationWorkspace v-else-if="session" :session-id="sessionId" :can-manage="session.can_manage_plan !== false" />
    <StateView v-else kind="loading" title="Übung wird geladen …" />
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import StateView from '@/components/common/StateView.vue'
import ParticipationWorkspace from '@/components/participation/ParticipationWorkspace.vue'
import TrainingSessionHeader from '@/components/training/organisms/TrainingSessionHeader.vue'
import { useTrainingStore } from '@/stores/training'

const props = defineProps<{ sessionId: number }>()
const router = useRouter()
const trainingStore = useTrainingStore()

// The store may still hold the exercise opened before.
const session = computed(() => (trainingStore.currentSession?.id === props.sessionId ? trainingStore.currentSession : null))
const failed = ref(false)

async function load(id: number) {
  failed.value = false
  try {
    await trainingStore.fetchSession(id)
  } catch {
    failed.value = !session.value
  }
}
watch(() => props.sessionId, id => { void load(id) }, { immediate: true })
</script>

<style scoped>
.participation-page { min-height: calc(100dvh - var(--topbar-height, 64px)); background: var(--jf-color-ground); }
@media (max-width: 1023.98px) { .participation-page { min-height: 0; } }
</style>
