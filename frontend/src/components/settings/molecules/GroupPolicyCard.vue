<template>
  <SettingsCategoryCard
    title="Gruppen"
    description="Ob ein Mitglied mehreren Gruppen angehören darf, z. B. „Dienstbetrieb“ und „Leistungsspange“. Übungen erreichen jedes Mitglied genau einmal, auch wenn es in mehreren gewählten Gruppen ist."
    icon="pi pi-sitemap"
  >
    <StateView v-if="store.loading && !store.overview" kind="loading" />
    <StateView
      v-else-if="!store.overview"
      kind="error"
      :message="store.error ?? undefined"
      @retry="store.fetchPolicies()"
    />
    <form v-else class="group-policy" @submit.prevent="save">
      <Message v-if="store.error" severity="error" :closable="false">{{ store.error }}</Message>

      <SettingsCheckbox
        v-model="orgDraft"
        field-id="group-policy-org"
        label="Standard der Organisation: mehrere Gruppen pro Mitglied erlauben"
        help-text="Gilt für Abteilungen ohne eigene Einstellung und für zentrale Gruppen."
        :disabled="!store.overview.organization.editable"
      />

      <section v-if="store.overview.departments.length" class="group-policy__departments" aria-labelledby="group-policy-departments">
        <h3 id="group-policy-departments" class="group-policy__heading">Abteilungen</h3>
        <div v-for="row in store.overview.departments" :key="row.id" class="group-policy__row">
          <span class="group-policy__name">
            <span class="group-policy__dot" :style="{ background: row.color || 'var(--jf-color-border)' }" aria-hidden="true"></span>
            {{ row.name }}
          </span>
          <Select
            v-model="departmentDrafts[row.id]"
            :options="optionsFor()"
            option-label="label"
            option-value="value"
            :disabled="!row.editable"
            :aria-label="`Gruppen-Einstellung für ${row.name}`"
            class="group-policy__select"
          />
          <StatusBadge
            class="group-policy__badge"
            :label="effectiveOf(row.id) ? 'Mehrere Gruppen' : 'Eine Gruppe'"
            :severity="effectiveOf(row.id) ? 'info' : 'neutral'"
            :icon="effectiveOf(row.id) ? 'pi pi-clone' : 'pi pi-stop'"
          />
        </div>
        <p v-if="readOnlyNames" class="group-policy__hint">
          {{ readOnlyNames }} {{ readOnlyCount === 1 ? 'ist' : 'sind' }} nur lesbar: Dort fehlt dir das Recht „Gruppen bearbeiten“.
        </p>
      </section>

      <div class="group-policy__actions">
        <span v-if="saved" class="group-policy__saved" role="status"><i class="pi pi-check" aria-hidden="true"></i> Gespeichert</span>
        <Button label="Abbrechen" severity="secondary" :disabled="!changes.length || store.saving" @click="reset" />
        <Button label="Speichern" type="submit" :loading="store.saving" :disabled="!changes.length" />
      </div>
    </form>

    <GroupPolicyConflictDialog :conflict="store.conflict" @close="store.clearConflict()" />
  </SettingsCategoryCard>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import Button from 'primevue/button'
import Message from 'primevue/message'
import Select from 'primevue/select'
import StateView from '@/components/common/StateView.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import SettingsCategoryCard from '../atoms/SettingsCategoryCard.vue'
import SettingsCheckbox from '../atoms/SettingsCheckbox.vue'
import GroupPolicyConflictDialog from './GroupPolicyConflictDialog.vue'
import { useGroupPoliciesStore, type GroupPolicyChange } from '@/stores/groupPolicies'

/** Select values; PrimeVue treats a null option value as "nothing selected". */
type Choice = 'inherit' | 'single' | 'multi'

const store = useGroupPoliciesStore()
const orgDraft = ref(false)
const departmentDrafts = reactive<Record<number, Choice>>({})
const saved = ref(false)

function choiceOf(value: boolean | null): Choice {
  if (value === null) return 'inherit'
  return value ? 'multi' : 'single'
}

function valueOf(choice: Choice): boolean | null {
  if (choice === 'inherit') return null
  return choice === 'multi'
}

function reset() {
  const overview = store.overview
  if (!overview) return
  orgDraft.value = overview.organization.value
  overview.departments.forEach((row) => { departmentDrafts[row.id] = choiceOf(row.value) })
}

watch(() => store.overview, reset)

onMounted(() => {
  if (store.overview) reset()
  void store.fetchPolicies()
})

function optionsFor() {
  return [
    { value: 'inherit', label: `Wie Organisation (${orgDraft.value ? 'mehrere' : 'nur eine'})` },
    { value: 'single', label: 'Nur eine Gruppe' },
    { value: 'multi', label: 'Mehrere Gruppen erlaubt' },
  ]
}

function effectiveOf(departmentId: number): boolean {
  const value = valueOf(departmentDrafts[departmentId] ?? 'inherit')
  return value ?? orgDraft.value
}

const changes = computed<GroupPolicyChange[]>(() => {
  const overview = store.overview
  if (!overview) return []
  const result: GroupPolicyChange[] = []
  if (orgDraft.value !== overview.organization.value) result.push({ target: 'org', value: orgDraft.value })
  overview.departments.forEach((row) => {
    const value = valueOf(departmentDrafts[row.id] ?? 'inherit')
    if (value !== row.value) result.push({ target: row.id, value })
  })
  return result
})

// A new edit hides "Gespeichert"; reloading after the save (no changes left) keeps it.
watch(changes, (pending) => { if (pending.length) saved.value = false })

const readOnlyRows = computed(() => store.overview?.departments.filter((row) => !row.editable) ?? [])
const readOnlyCount = computed(() => readOnlyRows.value.length)
const readOnlyNames = computed(() => readOnlyRows.value.map((row) => row.name).join(', '))

async function save() {
  if (!changes.value.length) return
  saved.value = await store.saveChanges(changes.value)
}
</script>

<style scoped>
.group-policy {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-4);
}

.group-policy__departments {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-2);
}

.group-policy__heading {
  margin: 0;
  font-size: var(--jf-text-sm);
  font-weight: var(--jf-weight-semibold);
  color: var(--jf-color-text-muted);
}

.group-policy__row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(220px, 280px) 9rem;
  align-items: center;
  gap: var(--jf-space-3);
  padding: var(--jf-space-2) 0;
  border-top: 1px solid var(--jf-color-border);
}

.group-policy__name {
  display: flex;
  align-items: center;
  gap: var(--jf-space-2);
  min-width: 0;
  font-weight: var(--jf-weight-medium);
  overflow-wrap: anywhere;
}

.group-policy__dot {
  flex: none;
  width: 9px;
  height: 9px;
  border-radius: 50%;
}

.group-policy__select {
  width: 100%;
  min-height: var(--jf-touch-target);
}

.group-policy__badge {
  justify-self: end;
}

.group-policy__hint {
  margin: 0;
  color: var(--jf-color-text-muted);
  font-size: var(--jf-text-sm);
}

.group-policy__actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: var(--jf-space-2);
}

.group-policy__saved {
  margin-right: auto;
  color: var(--jf-color-success);
  font-size: var(--jf-text-sm);
}

@media (max-width: 640px) {
  .group-policy__row {
    grid-template-columns: minmax(0, 1fr) auto;
  }

  .group-policy__select {
    grid-column: 1 / -1;
    grid-row: 2;
  }
}
</style>
