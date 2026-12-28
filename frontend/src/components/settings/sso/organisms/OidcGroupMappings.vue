<!-- Groups of the identity provider → departments and roles in JF-Manager. -->
<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import AppDialog from '@/components/common/AppDialog.vue'
import Dropdown from 'primevue/dropdown'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import MultiSelect from 'primevue/multiselect'
import Tag from 'primevue/tag'
import { useConfirm } from 'primevue/useconfirm'
import { useToast } from 'primevue/usetoast'
import { useSsoSetupStore } from '@/stores/ssoSetup'
import type { OIDCGroupMapping, OIDCGroupMappingCreate } from '@/types/oidc'
import { getApiErrorMessage } from '@/utils/apiError'
import SettingsCheckbox from '../../atoms/SettingsCheckbox.vue'

const props = withDefaults(defineProps<{
  canEdit: boolean
  /** Groups of the last trial login; offers to map those without a mapping. */
  groups?: string[]
  /** Groups that already have a meaning (admin and staff group). */
  knownGroups?: string[]
}>(), { groups: () => [], knownGroups: () => [] })

const store = useSsoSetupStore()
const confirm = useConfirm()
const toast = useToast()

const dialogVisible = ref(false)
const saving = ref(false)
const loadingOptions = ref(false)
const error = ref('')
const draft = reactive<Required<OIDCGroupMappingCreate>>({
  group_claim_value: '', department: null, auth_group_ids: [], revoke_on_mismatch: true,
})
const roles = computed(() =>
  store.roleGroups.filter((group) => group.scope === (draft.department ? 'department' : 'organization')),
)
watch(() => draft.department, () => { draft.auth_group_ids = [] })

const preview = computed(() =>
  props.groups.map((group) => ({
    group,
    known: props.knownGroups.includes(group),
    targets: store.mappings.filter((mapping) => mapping.group_claim_value === group),
  })),
)

function roleNames(mapping: OIDCGroupMapping): string[] {
  return mapping.auth_groups.map((group) => group.role_name ?? group.name)
}

function describe(mapping: OIDCGroupMapping): string {
  return `${mapping.department_name || 'Ganze Organisation'}: ${roleNames(mapping).join(', ')}`
}

function warnings(mapping: OIDCGroupMapping): string[] {
  return [
    ...(mapping.privileged ? ['Vergibt Verwaltungsrechte. Wer beim Anmeldedienst Gruppen pflegt, vergibt damit diese Rechte.'] : []),
    ...(mapping.revoke_on_mismatch ? [] : ['Die Rolle bleibt, auch wenn die Person die Gruppe verlässt.']),
    ...(mapping.department === null ? ['Gilt für die ganze Organisation, nicht nur für eine Abteilung.'] : []),
  ]
}

async function openDialog(group = '') {
  Object.assign(draft, { group_claim_value: group, department: null, auth_group_ids: [], revoke_on_mismatch: true })
  error.value = ''
  dialogVisible.value = true
  loadingOptions.value = true
  try {
    await store.fetchMappingOptions()
  } catch (err) {
    error.value = getApiErrorMessage(err, 'Abteilungen und Rollen konnten nicht geladen werden.')
  } finally {
    loadingOptions.value = false
  }
}

async function submit() {
  error.value = ''
  saving.value = true
  try {
    await store.createMapping({ ...draft, group_claim_value: draft.group_claim_value.trim() })
    dialogVisible.value = false
  } catch (err) {
    error.value = getApiErrorMessage(err, 'Die Zuordnung konnte nicht angelegt werden.')
  } finally {
    saving.value = false
  }
}

function askDelete(mapping: OIDCGroupMapping) {
  confirm.require({
    message: `Zuordnung für „${mapping.group_claim_value}“ löschen? Die daraus vergebenen Rollen entfallen sofort.`,
    header: 'Zuordnung löschen',
    icon: 'pi pi-exclamation-triangle',
    acceptLabel: 'Löschen',
    rejectLabel: 'Abbrechen',
    accept: async () => {
      try {
        await store.deleteMapping(mapping.id)
      } catch (err) {
        toast.add({ severity: 'error', summary: 'Fehler', detail: getApiErrorMessage(err, 'Löschen fehlgeschlagen'), life: 8000 })
      }
    },
  })
}

onMounted(async () => {
  try {
    await store.fetchMappings()
  } catch (err) {
    toast.add({ severity: 'error', summary: 'Fehler', detail: getApiErrorMessage(err, 'Zuordnungen konnten nicht geladen werden'), life: 8000 })
  }
})
</script>

<template>
  <div class="group-mappings">
    <section v-if="groups.length" class="preview" aria-labelledby="mapping-preview-title">
      <h4 id="mapping-preview-title">Gruppen aus der Probeanmeldung</h4>
      <ul>
        <li v-for="item in preview" :key="item.group">
          <code>{{ item.group }}</code>
          <div v-if="item.targets.length">
            <div v-for="target in item.targets" :key="target.id">→ {{ describe(target) }}</div>
          </div>
          <span v-else-if="item.known">→ Admin- oder Staff-Gruppe</span>
          <template v-else>
            <span class="muted">keine Zuordnung</span>
            <Button v-if="canEdit" type="button" label="Zuordnen" size="small" severity="secondary" outlined :aria-label="`${item.group} zuordnen`" @click="openDialog(item.group)" />
          </template>
        </li>
      </ul>
    </section>

    <DataTable :value="store.mappings" :loading="store.loadingMappings">
      <template #empty>Noch keine Zuordnungen.</template>
      <Column header="Gruppe">
        <template #body="{ data }"><code>{{ data.group_claim_value }}</code></template>
      </Column>
      <Column header="Abteilung">
        <template #body="{ data }">{{ data.department_name || 'Ganze Organisation' }}</template>
      </Column>
      <Column header="Rollen">
        <template #body="{ data }">
          <div class="roles"><Tag v-for="name in roleNames(data)" :key="name" :value="name" severity="secondary" /></div>
          <ul v-if="warnings(data).length" class="warnings">
            <li v-for="text in warnings(data)" :key="text"><i class="pi pi-exclamation-triangle" aria-hidden="true"></i> {{ text }}</li>
          </ul>
        </template>
      </Column>
      <Column header="Entzug beim Verlassen">
        <template #body="{ data }">{{ data.revoke_on_mismatch ? 'ja' : 'nein' }}</template>
      </Column>
      <Column v-if="canEdit" style="width: 4rem">
        <template #body="{ data }">
          <Button type="button" icon="pi pi-trash" severity="danger" text rounded :aria-label="`Zuordnung für ${data.group_claim_value} löschen`" @click.stop="askDelete(data)" />
        </template>
      </Column>
    </DataTable>

    <Button v-if="canEdit" type="button" label="Zuordnung hinzufügen" icon="pi pi-plus" severity="secondary" outlined @click="openDialog()" />

    <AppDialog v-model:visible="dialogVisible" header="Gruppe zuordnen" :style="{ width: 'min(40rem, 95vw)' }">
      <form id="mapping-form" class="mapping-form" @submit.prevent="submit">
        <div class="field">
          <label for="mapping-group">Gruppe beim Anmeldedienst</label>
          <InputText id="mapping-group" v-model="draft.group_claim_value" placeholder="z. B. jf-wache1" required />
          <small>Genau wie im ID-Token, auch bei Groß- und Kleinschreibung.</small>
        </div>
        <div class="field">
          <label for="mapping-department">Abteilung</label>
          <Dropdown v-model="draft.department" input-id="mapping-department" :options="store.departments" option-label="name" option-value="id" placeholder="Ganze Organisation" show-clear :loading="loadingOptions" />
        </div>
        <div class="field">
          <label for="mapping-roles">Rollen</label>
          <MultiSelect v-model="draft.auth_group_ids" input-id="mapping-roles" :options="roles" option-label="name" option-value="id" placeholder="Rollen wählen" :loading="loadingOptions" display="chip" filter />
        </div>
        <SettingsCheckbox
          v-model="draft.revoke_on_mismatch"
          label="Rolle entziehen, wenn die Person die Gruppe verlässt"
          field-id="new_oidc_mapping_revoke"
          help-text="Wirkt bei der nächsten Anmeldung. Von Hand vergebene Rollen bleiben."
        />
        <Message v-if="error" severity="error" :closable="false">{{ error }}</Message>
      </form>
      <template #footer>
        <Button type="button" label="Abbrechen" severity="secondary" @click="dialogVisible = false" />
        <Button type="submit" form="mapping-form" label="Hinzufügen" icon="pi pi-check" :loading="saving" :disabled="!draft.group_claim_value.trim() || !draft.auth_group_ids?.length" />
      </template>
    </AppDialog>
  </div>
</template>

<style scoped>
.group-mappings { display: flex; flex-direction: column; align-items: flex-start; gap: var(--jf-space-2); min-width: 0; }
.group-mappings > * { max-width: 100%; }
.group-mappings > .p-datatable, .preview { width: 100%; }
.preview h4 { margin: 0 0 var(--jf-space-1); font-size: var(--jf-text-md); }
.preview ul { display: flex; flex-direction: column; gap: var(--jf-space-1); margin: 0; padding: 0; list-style: none; }
.preview li { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1); min-height: 44px; }
.preview :deep(.p-button) { min-height: 44px; }
.muted, small { color: var(--jf-color-text-muted); }
.roles { display: flex; flex-wrap: wrap; gap: var(--jf-space-0-5); }
.warnings { margin: var(--jf-space-0-5) 0 0; padding: 0; list-style: none; font-size: var(--jf-text-xs); color: var(--jf-color-warning); }
.mapping-form { display: flex; flex-direction: column; gap: var(--jf-space-2); }
.field { display: flex; flex-direction: column; gap: 6px; }
label { font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
code { overflow-wrap: anywhere; }
</style>
