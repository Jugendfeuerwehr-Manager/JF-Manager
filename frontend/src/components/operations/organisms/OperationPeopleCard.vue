<template>
  <section class="card" aria-labelledby="op-people">
    <div>
      <h2 id="op-people">Einsatzleitung und Kräfte im Gerätehaus</h2>
      <p class="muted">Trägt die Einsatzleitung oder die Funkzentrale ein. Wer auf einem Fahrzeug sitzt, steht im Fahrzeugbericht.</p>
    </div>
    <div class="columns">
      <div class="column">
        <h3>Einsatzleitung</h3>
        <p v-if="!editable">{{ operation.leader_name || 'nicht eingetragen' }}</p>
        <template v-else>
          <Select
            :model-value="operation.leader_member" :options="store.candidates" option-label="name" option-value="id" filter show-clear placeholder="Person wählen"
            aria-label="Einsatzleitung" @update:model-value="setLeader"
          />
          <label class="field">oder Name, wenn von einer anderen Wehr
            <InputText v-model="leaderName" maxlength="30" :disabled="operation.leader_member !== null" @change="store.update({ leader: leaderName.trim() })" />
          </label>
        </template>
      </div>
      <div v-for="group in groups" :key="group.place" class="column">
        <h3>{{ group.label }}, {{ group.people.length === 1 ? '1 Person' : `${group.people.length} Personen` }}</h3>
        <ul v-if="group.people.length" class="lines">
          <li v-for="person in group.people" :key="person.id">
            <span>{{ person.member_name }}</span>
            <Button v-if="editable && !person.confirmed_at" icon="pi pi-times" text rounded severity="secondary" :aria-label="`${person.member_name} entfernen`" @click="store.removeLine('people', person.id)" />
          </li>
        </ul>
      </div>
    </div>
    <form v-if="editable" class="row" @submit.prevent="add">
      <Select v-model="member" :options="free" option-label="name" option-value="id" filter placeholder="Person hinzufügen" aria-label="Person hinzufügen" class="grow" />
      <Select v-model="place" :options="PLACES" option-label="label" option-value="place" aria-label="Wo" />
      <Button type="submit" label="Hinzufügen" severity="secondary" outlined :disabled="!member || store.busy" />
    </form>
  </section>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Select from 'primevue/select'
import { useOperationsStore } from '@/stores/operations'
import type { Operation, OperationPlace } from '@/types/operations'

const PLACES: { place: Exclude<OperationPlace, 'vehicle'>; label: string }[] = [
  { place: 'control', label: 'Funkzentrale' },
  { place: 'station', label: 'Bereitschaft im Gerätehaus' },
  { place: 'scene', label: 'Einsatzstelle ohne Fahrzeug' },
]
const props = defineProps<{ operation: Operation; editable: boolean }>()
const store = useOperationsStore()
const member = ref<number | null>(null)
const place = ref<OperationPlace>('station')
const leaderName = ref('')
watch(() => props.operation.leader, (leader) => { leaderName.value = leader }, { immediate: true })

const groups = computed(() =>
  PLACES.map((entry) => ({ ...entry, people: props.operation.people.filter((person) => person.place === entry.place) }))
    .filter((entry) => entry.place !== 'scene' || entry.people.length),
)
const free = computed(() => {
  const present = new Set(props.operation.people.map((person) => person.member))
  return store.candidates.filter((candidate) => !present.has(candidate.id))
})

function setLeader(id: number | null) {
  void store.update(id === null ? { leader_member: null, leader: '' } : { leader_member: id })
}
async function add() {
  if (await store.addLine('people', { member: member.value, place: place.value })) member.value = null
}
</script>

<style scoped src="./operationCards.css"></style>
<style scoped>
.columns { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(16rem, 100%), 1fr)); gap: var(--jf-space-2) var(--jf-space-3); }
.column { display: grid; gap: var(--jf-space-1); align-content: start; min-width: 0; font-size: var(--jf-text-sm); }
.column > p { margin: 0; }
</style>
