<template>
  <div class="delegated">
    <div class="person-pick">
      <label for="rights-person">Person</label>
      <select id="rights-person" v-model="personId" :disabled="store.saving || store.pending.length > 0">
        <option :value="ownId">Meine Rechte</option>
        <option v-for="person in people" :key="person.id" :value="person.id">{{ person.name }}</option>
      </select>
      <small v-if="store.pending.length" class="muted">Erst speichern oder verwerfen, dann die Person wechseln.</small>
      <small v-else-if="!people.length" class="muted">Du darfst keine Rollen weitergeben und siehst deshalb nur deine eigenen Rechte.</small>
    </div>
    <UserRightsSection v-if="personId" :user-id="personId" :person-name="personName" />
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import UserRightsSection from '@/components/rights/organisms/UserRightsSection.vue'
import { useAuthStore } from '@/stores/auth'
import { useUserRightsStore } from '@/stores/userRights'

const auth = useAuthStore()
const store = useUserRightsStore()
const ownId = computed(() => auth.user?.id ?? 0)
const personId = ref<number>(ownId.value)
const people = computed(() => store.options?.people ?? [])
const personName = computed(() => {
  if (personId.value === ownId.value) return auth.user?.first_name || 'du'
  return people.value.find(person => person.id === personId.value)?.name ?? 'diese Person'
})
</script>

<style scoped>
.delegated { display: flex; flex-direction: column; gap: var(--jf-space-3); }
.person-pick { display: flex; flex-direction: column; gap: var(--jf-space-0-5); max-width: 28rem; }
.person-pick label { font-weight: var(--jf-weight-semibold); }
select { min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1); border: 1px solid var(--p-form-field-border-color); border-radius: var(--jf-radius-md); background: var(--p-form-field-background); color: var(--jf-color-text); font: inherit; }
select:focus-visible { outline: var(--jf-focus-ring); }
.muted { color: var(--jf-color-text-muted); }
</style>
