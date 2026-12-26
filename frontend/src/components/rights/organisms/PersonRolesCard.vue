<template>
  <SettingsCard title="Rollen">
    <p v-if="!places.length" class="muted">{{ personName }} kann sich anmelden, sieht aber noch nichts.<template v-if="!readonly && assignsAnything"> Gib eine erste Rolle.</template></p>
    <ul v-else class="places">
      <li v-for="place in places" :key="place.key">
        <div class="place">
          <span class="where">{{ place.name }}</span>
          <div v-for="role in place.roles" :key="role.id" class="role">
            <strong>{{ role.name }}</strong>
            <span v-if="role.external" class="external"><i class="pi pi-lock" aria-hidden="true" />aus LDAP oder Single Sign-On</span>
            <small v-if="role.description">{{ role.description }}</small>
          </div>
        </div>
        <Button v-if="!readonly && place.editable" label="Ändern" severity="secondary" text :aria-label="`Rollen in ${place.name} ändern`" @click="open(place.key)" />
      </li>
    </ul>
    <Button
      v-if="!readonly && freePlaces.length"
      :label="places.length ? 'Rolle an anderem Ort' : 'Rolle geben'"
      icon="pi pi-plus"
      :severity="places.length ? 'secondary' : undefined"
      :outlined="places.length > 0"
      class="add"
      @click="open('')"
    />
    <p v-if="!readonly && !assignsAnything" class="muted">Für deine Abteilung ist noch keine Rolle zur Vergabe freigegeben. Das macht die Administration unter „Rollen“.</p>
    <p v-if="readonly && readonlyHint" class="muted">{{ readonlyHint }}</p>
    <RolePickerDialog v-model:visible="pickerOpen" :person-name="personName" :place-key="placeKey" :place-keys="freePlaces" @saved="emit('changed')" />
  </SettingsCard>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import Button from 'primevue/button'
import RolePickerDialog from '@/components/rights/molecules/RolePickerDialog.vue'
import SettingsCard from '@/components/settings/molecules/SettingsCard.vue'
import { useUserRightsStore } from '@/stores/userRights'

/** The roles of a person, place by place. */
withDefaults(defineProps<{ personName: string; readonly?: boolean; readonlyHint?: string }>(), { readonly: false, readonlyHint: '' })
const emit = defineEmits<{ changed: [] }>()

const store = useUserRightsStore()
const pickerOpen = ref(false)
const placeKey = ref('')

const assignsAnything = computed(() => !store.options || store.options.roles.length > 0)
const assignableAt = (departmentId: number | null) => Boolean(store.options?.roles.some(role => role.department_ids.includes(departmentId)))

const columns = computed(() => store.columns.map(column => ({
  ...column,
  editable: assignableAt(column.departmentId),
  roles: store.roles
    .filter(row => row.kind !== 'individual' && row.kind !== 'superuser' && row.department_id === column.departmentId)
    .map(row => ({
      id: row.template_id ?? row.role,
      name: row.role,
      description: store.options?.roles.find(role => role.id === row.template_id)?.description ?? '',
      external: row.sources.length > 0 && row.sources.every(source => source.source !== 'local'),
    })),
})))
const places = computed(() => columns.value.filter(column => column.roles.length))
const freePlaces = computed(() => columns.value.filter(column => !column.roles.length && column.editable).map(column => column.key))

function open(key: string) {
  placeKey.value = key
  pickerOpen.value = true
}

defineExpose({ open })
</script>

<style scoped>
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.places { margin: 0; padding: 0; list-style: none; }
.places li { display: flex; align-items: flex-start; gap: var(--jf-space-1); padding: var(--jf-space-1-5) 0; border-top: 1px solid var(--jf-color-border); }
.place { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: var(--jf-space-0-5); }
.where { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.role { display: flex; flex-wrap: wrap; align-items: center; gap: 0 var(--jf-space-1); }
.role strong { font-weight: var(--jf-weight-semibold); }
.role small { flex: 1 0 100%; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.external { display: inline-flex; align-items: center; gap: 4px; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.external i { font-size: 0.75rem; }
.places :deep(.p-button), .add { min-height: var(--jf-touch-target); }
</style>
