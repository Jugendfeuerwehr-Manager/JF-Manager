<template>
  <AppDialog
    v-model:visible="visible"
    :header="isEdit ? 'Lagerort bearbeiten' : 'Neuer Lagerort'"
    :style="{ width: '500px' }"
    :closable="!loading"
  >
    <Message v-if="memberChoices.error.value" severity="error" :closable="false">{{ memberChoices.error.value }}</Message>
    <div class="location-form">
      <div class="field">
        <label for="name">Name *</label>
        <InputText id="name" v-model="form.name" class="w-full" placeholder="z.B. Schrank 1, Raum A" />
      </div>

      <div class="field">
        <label for="parent">Übergeordneter Lagerort</label>
        <Dropdown
          id="parent"
          v-model="form.parent"
          :options="parentOptions"
          option-label="label"
          option-value="value"
          placeholder="Keiner (Hauptlagerort)"
          show-clear
          class="w-full"
        />
      </div>

      <div v-if="!form.is_member" class="field">
        <label for="department">Abteilung</label>
        <Dropdown
          id="department"
          v-model="form.department"
          :options="ownerOptions"
          option-label="label"
          option-value="value"
          :disabled="form.parent !== null"
          class="w-full"
        />
        <small class="text-muted">
          <template v-if="form.parent !== null">Ein Unterlagerort gehört immer zur Abteilung seines übergeordneten Lagerorts.</template>
          <template v-else-if="form.department === null">Zentrale Lagerorte nutzen alle Abteilungen für ihr eigenes Material.</template>
          <template v-else>Nur diese Abteilung kann den Lagerort bearbeiten.</template>
        </small>
      </div>

      <div v-if="!form.is_member && form.department !== null" class="field">
        <label for="shared">Freigegeben für</label>
        <MultiSelect
          id="shared"
          v-model="form.shared_with"
          :options="shareOptions"
          option-label="label"
          option-value="value"
          placeholder="Keine weitere Abteilung"
          display="chip"
          class="w-full"
        />
        <small class="text-muted">
          Freigegebene Abteilungen lagern und zählen hier ihr eigenes Material. Unterlagerorte übernehmen die Freigabe.
        </small>
      </div>

      <Divider />

      <div class="field">
        <div class="flex align-items-center gap-2">
          <Checkbox v-model="form.is_member" input-id="isMember" binary />
          <label for="isMember">Mitglieder-Lagerort (für Ausleihen)</label>
        </div>
        <small class="text-muted">
          Aktivieren Sie dies, um diesen Lagerort einem Mitglied zuzuordnen. Artikel an diesem Ort gelten als ausgeliehen.
        </small>
      </div>

      <div v-if="form.is_member" class="field">
        <label for="member">Mitglied *</label>
        <Dropdown
          id="member"
          v-model="form.member"
          :options="memberOptions"
          option-label="label"
          option-value="value"
          placeholder="Mitglied auswählen"
          filter
          class="w-full"
        />
      </div>
    </div>

    <template #footer>
      <Button label="Abbrechen" severity="secondary" text @click="closeDialog" :disabled="loading" />
      <Button
        :label="isEdit ? 'Speichern' : 'Erstellen'"
        icon="pi pi-check"
        :loading="loading"
        @click="submit"
        :disabled="!isValid"
      />
    </template>
  </AppDialog>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import AppDialog from '@/components/common/AppDialog.vue'
import Message from 'primevue/message'
import InputText from 'primevue/inputtext'
import Dropdown from 'primevue/dropdown'
import MultiSelect from 'primevue/multiselect'
import Checkbox from 'primevue/checkbox'
import Divider from 'primevue/divider'
import Button from 'primevue/button'
import { useInventoryStore } from '@/stores/inventory'
import { useAuthStore } from '@/stores/auth'
import { useDepartmentsStore } from '@/stores/departments'
import { getApiErrorMessage } from '@/utils/apiError'
import { useRoleMemberOptions } from '@/composables/useRoleMemberOptions'
import { useToast } from 'primevue/usetoast'
import type { StorageLocation, StorageLocationCreate, StorageLocationUpdate } from '@/types/inventory'

interface Props {
  modelValue: boolean
  location?: StorageLocation | null
  defaultParent?: number | null
}

const props = withDefaults(defineProps<Props>(), {
  location: null,
  defaultParent: null
})

const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  success: [location: StorageLocation]
}>()

const inventoryStore = useInventoryStore()
const authStore = useAuthStore()
const departmentsStore = useDepartmentsStore()
const memberChoices = useRoleMemberOptions('inventory')
const toast = useToast()

const loading = ref(false)

interface LocationForm {
  name: string
  parent: number | null
  is_member: boolean
  member: number | null
  department: number | null
  shared_with: number[]
}

const form = ref<LocationForm>(emptyForm())

function emptyForm(): LocationForm {
  return { name: '', parent: null, is_member: false, member: null, department: null, shared_with: [] }
}

const isOrgWide = computed(() => authStore.isOrgWide || Boolean(authStore.user?.is_superuser))

/** Owner choices: org-wide users may pick any department or "Zentral", others only their own departments. */
const ownerOptions = computed(() => {
  const departments = isOrgWide.value ? inventoryStore.shareDepartments : departmentsStore.departments
  const options = departments.map((d) => ({ value: d.id as number | null, label: d.name }))
  if (!isOrgWide.value && form.value.department !== null) return options
  return [{ value: null, label: 'Zentral (alle Abteilungen)' }, ...options]
})

const shareOptions = computed(() =>
  inventoryStore.shareDepartments
    .filter((d) => d.id !== form.value.department)
    .map((d) => ({ value: d.id, label: d.name }))
)

function locationById(id: number | null) {
  return id === null ? undefined : inventoryStore.locations.find((l) => l.id === id)
}

function defaultDepartment(): number | null {
  if (departmentsStore.activeDepartmentId !== null) return departmentsStore.activeDepartmentId
  if (isOrgWide.value) return null
  return departmentsStore.departments[0]?.id ?? null
}

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value)
})

const isEdit = computed(() => !!props.location)

const isValid = computed(() => {
  if (!form.value.name) return false
  if (form.value.is_member && !form.value.member) return false
  return true
})

// Filter out the current location and its children from parent options
const parentOptions = computed(() => {
  return inventoryStore.locations
    .filter((l) => {
      // Can't be its own parent
      if (props.location && l.id === props.location.id) return false
      // Can't be a member location as parent
      if (l.is_member) return false
      return true
    })
    .map((l) => ({
      value: l.id,
      label: l.full_path || l.name
    }))
})

const memberOptions = computed(() => memberChoices.memberOptions.value)

// Initialize form from props
watch(
  () => props.modelValue,
  async (newVal) => {
    if (newVal) {
      // Load members if not loaded
      if (memberChoices.members.value.length === 0) {
        await memberChoices.load()
      }

      if (inventoryStore.shareDepartments.length === 0) {
        await inventoryStore.fetchShareDepartments()
      }

      if (props.location) {
        form.value = {
          name: props.location.name,
          parent: props.location.parent,
          is_member: props.location.is_member,
          member: props.location.member,
          department: props.location.department,
          shared_with: [...(props.location.shared_with ?? [])]
        }
        return
      }
      form.value = { ...emptyForm(), parent: props.defaultParent || null, department: defaultDepartment() }
      applyParent(form.value.parent)
    }
  },
  { immediate: true }
)

/** A sublocation belongs to its parent's department and starts with the parent's sharing. */
function applyParent(parentId: number | null) {
  const parent = locationById(parentId)
  if (!parent) return
  form.value.department = parent.department
  if (!isEdit.value) form.value.shared_with = [...(parent.shared_with ?? [])]
}

watch(
  () => form.value.parent,
  (parentId, previous) => {
    if (parentId === previous) return
    applyParent(parentId)
  }
)

// Central locations are open to every department; a sharing would be meaningless.
watch(
  () => form.value.department,
  (department) => {
    if (department === null) form.value.shared_with = []
    else form.value.shared_with = form.value.shared_with.filter((id) => id !== department)
  }
)

// Clear member when is_member is unchecked
watch(
  () => form.value.is_member,
  (isMember) => {
    if (!isMember) {
      form.value.member = null
    }
  }
)

function closeDialog() {
  visible.value = false
}

async function submit() {
  if (!isValid.value) return

  loading.value = true
  try {
    let result: StorageLocation

    const data: StorageLocationCreate & StorageLocationUpdate = {
      name: form.value.name,
      parent: form.value.parent || null,
      is_member: form.value.is_member,
      member: form.value.is_member ? form.value.member : null
    }
    if (!form.value.is_member) {
      data.department = form.value.department
      data.shared_with = form.value.department === null ? [] : form.value.shared_with
    }

    if (isEdit.value && props.location) {
      result = await inventoryStore.updateLocation(props.location.id, data)
      toast.add({
        severity: 'success',
        summary: 'Erfolg',
        detail: 'Lagerort wurde aktualisiert',
        life: 3000
      })
    } else {
      result = await inventoryStore.createLocation(data)
      toast.add({
        severity: 'success',
        summary: 'Erfolg',
        detail: 'Lagerort wurde erstellt',
        life: 3000
      })
    }

    emit('success', result)
    closeDialog()
  } catch (err: unknown) {
    const errorMessage = getApiErrorMessage(err, 'Der Lagerort konnte nicht gespeichert werden')
    toast.add({
      severity: 'error',
      summary: 'Fehler',
      detail: errorMessage,
      life: 8000
    })
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.location-form {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.field label {
  font-weight: 600;
  font-size: 0.875rem;
}

.text-muted {
  color: var(--text-color-secondary);
  font-size: 0.8rem;
}

.w-full {
  width: 100%;
}

.flex {
  display: flex;
}

.align-items-center {
  align-items: center;
}

.gap-2 {
  gap: 0.5rem;
}
</style>
