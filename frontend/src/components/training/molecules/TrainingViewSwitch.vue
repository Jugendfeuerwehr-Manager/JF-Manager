<script setup lang="ts">
/** The fixed switch between the plan of an exercise and its participants. */
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import SegmentedControl, { type SegmentedOption } from '@/components/common/SegmentedControl.vue'
import { useParticipationStore } from '@/stores/participation'

export type TrainingView = 'plan' | 'participation'

const props = defineProps<{ sessionId: number, view: TrainingView }>()
const router = useRouter()
const route = useRoute()
const store = useParticipationStore()

const options = computed<SegmentedOption<TrainingView>[]>(() => {
  const news = store.newResponses[props.sessionId] ?? 0
  return [
    { value: 'plan', label: 'Ablauf' },
    { value: 'participation', label: 'Teilnahme', count: news || null, countLabel: news === 1 ? '1 neue Rückmeldung' : `${news} neue Rückmeldungen` },
  ]
})

/** Replaces the entry: "back" leads to where the exercise was opened, not through every switch. */
function open(view: TrainingView) {
  if (view === props.view) return
  // On a tablet the plan may be open for editing; it should be so again afterwards.
  const query = route.query.edit === '1' ? { edit: '1' } : {}
  void router.replace({ name: view === 'plan' ? 'training-planner' : 'training-participation', params: { id: props.sessionId }, query })
}
</script>

<template>
  <SegmentedControl class="view-switch" :model-value="view" :options="options" label="Ansicht der Übung" @update:model-value="open" />
</template>

<style scoped>
.view-switch { flex-wrap: nowrap; }
</style>
