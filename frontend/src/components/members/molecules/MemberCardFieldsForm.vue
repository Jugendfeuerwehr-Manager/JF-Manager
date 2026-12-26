<template>
  <StateView v-if="loading" kind="loading" />
  <StateView v-else-if="!store.overview" kind="error" :message="store.error ?? undefined" @retry="load" />
  <form v-else ref="form" class="card-fields" @submit.prevent="save">
    <Message v-if="store.error" severity="error" :closable="false">{{ store.error }}</Message>

    <div class="card-fields__field">
      <label for="card-fields-target">Gilt für</label>
      <Select v-model="target" label-id="card-fields-target" :options="targets" option-label="label" option-value="value" :disabled="dirty" aria-label="Gilt für" fluid />
      <small v-if="dirty">Erst speichern oder verwerfen, dann wechseln.</small>
    </div>

    <label v-if="target !== 'org'" class="card-fields__own">
      <Checkbox v-model="own" binary input-id="card-fields-own" :disabled="!row?.editable" />
      <span>Eigene Auswahl für diese Abteilung</span>
    </label>

    <div class="card-fields__pair">
      <div class="card-fields__field">
        <label for="card-fields-first">Erste Angabe</label>
        <Select v-model="first" label-id="card-fields-first" :options="optionsWithout(second)" option-label="label" option-value="value" filter filter-placeholder="Suchen …" :disabled="!editable" aria-label="Erste Angabe" fluid />
      </div>
      <div class="card-fields__field">
        <label for="card-fields-second">Zweite Angabe</label>
        <Select v-model="second" label-id="card-fields-second" :options="[NONE, ...optionsWithout(first)]" option-label="label" option-value="value" filter filter-placeholder="Suchen …" :disabled="!editable" aria-label="Zweite Angabe" fluid />
      </div>
    </div>

    <figure class="card-fields__preview">
      <figcaption>So sieht die Karte aus</figcaption>
      <div class="card-fields__card">
        <span class="card-fields__avatar" aria-hidden="true">LW</span>
        <span class="card-fields__text">
          <strong>Lena Weber</strong>
          <span>{{ [...inlineLabels, 'Status'].join(' · ') }}</span>
        </span>
        <i class="pi pi-phone" aria-hidden="true"></i>
        <span v-for="label in detailLabels" :key="label" class="card-fields__detail">{{ label }} <span aria-hidden="true">…</span></span>
      </div>
    </figure>
    <small>Name, Bild, Status und Anrufen stehen immer auf der Karte. Wer für eine Angabe kein Recht hat, sieht sie auch hier nicht.</small>

    <div v-if="standalone || (saved && !dirty)" class="card-fields__actions">
      <span v-if="saved && !dirty" class="card-fields__saved" role="status"><i class="pi pi-check" aria-hidden="true"></i> Gespeichert</span>
      <template v-if="standalone">
        <Button label="Verwerfen" severity="secondary" text :disabled="!dirty || store.saving" @click="reset" />
        <Button type="submit" label="Speichern" :loading="store.saving" :disabled="!dirty" />
      </template>
    </div>
  </form>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import Message from 'primevue/message'
import Select from 'primevue/select'
import { useSettingsForm } from '@/composables/useSettingsForms'
import StateView from '@/components/common/StateView.vue'
import { useDepartmentsStore } from '@/stores/departments'
import { useMemberCardFieldsStore } from '@/stores/memberCardFields'
import { useMemberFieldsStore } from '@/stores/memberFields'
import { useQualificationsStore } from '@/stores/qualifications'
import type { MemberCardFieldsTarget } from '@/types/memberTable'
import { buildMemberColumns, CARD_INLINE_KEYS } from '@/utils/memberColumns'

/** Choose the one or two fields below the name on the phone cards, per organisation and department. */
interface Props {
  /** Outside the settings there is no shared save bar, so the form brings its own buttons. */
  standalone?: boolean
}
const props = withDefaults(defineProps<Props>(), { standalone: false })

const NONE = { value: '', label: 'Keine' }

const store = useMemberCardFieldsStore()
const departments = useDepartmentsStore()
const memberFields = useMemberFieldsStore()
const qualifications = useQualificationsStore()

const target = ref<MemberCardFieldsTarget>('org')
const own = ref(true)
const first = ref('')
const second = ref('')
const saved = ref(false)
const loading = ref(true)

const targets = computed<{ value: MemberCardFieldsTarget; label: string }[]>(() => [
  { value: 'org', label: 'Alle Abteilungen (Standard)' },
  ...(store.overview?.departments.map((entry) => ({ value: entry.id, label: entry.name })) ?? []),
])
const row = computed(() => store.rowOf(target.value))
const editable = computed(() => !!row.value?.editable && (target.value === 'org' || own.value))
const chosen = computed(() => [first.value, second.value].filter(Boolean))

const options = computed(() =>
  buildMemberColumns({
    statuses: [],
    groups: [],
    departments: [],
    showDepartments: target.value === 'org',
    qualificationTypes: qualifications.qualificationTypes,
    definitions: memberFields.applicableTo(target.value === 'org' ? [] : [target.value]),
    can: () => true,
  })
    .filter((column) => column.key !== 'status')
    .map((column) => ({ value: column.key, label: column.label })),
)
const labelOf = (key: string) => options.value.find((option) => option.value === key)?.label ?? 'nicht mehr vorhanden'
const inlineLabels = computed(() => chosen.value.filter((key) => CARD_INLINE_KEYS.includes(key)).map(labelOf))
const detailLabels = computed(() => chosen.value.filter((key) => !CARD_INLINE_KEYS.includes(key)).map(labelOf))

const dirty = computed(() => {
  if (!row.value?.editable) return false
  if (target.value !== 'org' && own.value !== (row.value.value !== null)) return true
  return editable.value && chosen.value.join() !== row.value.effective.join()
})

function optionsWithout(key: string) {
  return options.value.filter((option) => option.value !== key)
}

function show(fields: string[]) {
  first.value = fields[0] ?? ''
  second.value = fields[1] ?? ''
}

function reset() {
  if (!row.value) return
  own.value = target.value === 'org' || row.value.value !== null
  show(row.value.effective)
}

watch(row, reset)
watch(target, () => { saved.value = false })
// Following the organisation again: show what will apply.
watch(own, (value) => {
  if (!value && store.overview) show(store.overview.organization.effective)
})

async function load() {
  loading.value = true
  await Promise.all([
    store.fetchCardFields(),
    memberFields.ensureLoaded(),
    // Without the types only their entries are missing.
    qualifications.fetchQualificationTypes().catch(() => undefined),
  ])
  loading.value = false
}

onMounted(async () => {
  await load()
  const overview = store.overview
  if (!overview) return
  const active = overview.departments.find((entry) => entry.id === departments.activeDepartmentId && entry.editable)
  if (active) target.value = active.id
  else if (!overview.organization.editable) target.value = overview.departments.find((entry) => entry.editable)?.id ?? 'org'
  reset()
})

const form = ref<HTMLFormElement | null>(null)
if (!props.standalone) useSettingsForm({ title: 'Handykarten', dirty: () => dirty.value, saving: () => store.saving, form, reset })

async function save() {
  if (!dirty.value) return
  saved.value = await store.save(target.value, target.value === 'org' || own.value ? chosen.value : null)
}
</script>

<style scoped>
.card-fields {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-2);
}

.card-fields small {
  color: var(--jf-color-text-muted);
}

.card-fields__field {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: var(--jf-space-0-5);
  min-width: min(14rem, 100%);
}

.card-fields__field label {
  font-weight: var(--jf-weight-medium);
}

.card-fields__field :deep(.p-select) {
  min-height: var(--jf-touch-target);
}

.card-fields__own {
  display: flex;
  align-items: center;
  gap: var(--jf-space-1);
  min-height: var(--jf-touch-target);
  cursor: pointer;
}

.card-fields__pair {
  display: flex;
  flex-wrap: wrap;
  gap: var(--jf-space-2);
}

.card-fields__preview {
  max-width: 24rem;
  margin: 0;
}

.card-fields__preview figcaption {
  margin-bottom: var(--jf-space-0-5);
  color: var(--jf-color-text-muted);
  font-size: var(--jf-text-sm);
}

.card-fields__card {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--jf-space-1);
  padding: var(--jf-space-1);
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-lg);
  background: var(--jf-color-card);
}

.card-fields__avatar {
  display: grid;
  place-items: center;
  flex: none;
  width: 40px;
  height: 40px;
  border-radius: 999px;
  background: var(--surface-hover);
  font-size: var(--jf-text-sm);
  font-weight: var(--jf-weight-bold);
}

.card-fields__text {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
}

.card-fields__text span {
  color: var(--jf-color-text-muted);
  font-size: var(--jf-text-sm);
}

.card-fields__detail {
  flex: 1 0 100%;
  padding-top: var(--jf-space-0-5);
  border-top: 1px solid var(--jf-color-border);
  color: var(--jf-color-text-muted);
  font-size: var(--jf-text-sm);
}

.card-fields__card i {
  color: var(--jf-color-primary);
}

.card-fields__actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: var(--jf-space-1);
}

.card-fields__actions :deep(.p-button) {
  min-height: var(--jf-touch-target);
}

.card-fields__saved {
  margin-right: auto;
  color: var(--jf-color-success);
  font-size: var(--jf-text-sm);
}
</style>
