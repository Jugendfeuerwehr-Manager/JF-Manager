<template>
  <OverviewHeader
    v-if="split || !open"
    :eyebrow="isMobile ? undefined : 'Zugang'"
    :back-to="isMobile ? '/settings' : undefined"
    back-label="Einstellungen"
    title="Rollen"
    subtitle="Was Betreuer, Jugendleiter und andere dürfen"
  >
    <template v-if="canCreate" #actions>
      <Button label="Neue Rolle" icon="pi pi-plus" :disabled="store.saving" @click="router.push('/settings/roles/neu')" />
    </template>
  </OverviewHeader>
  <PageBackLink v-else to="/settings/roles" label="Rollen" />

  <Message v-if="store.error" severity="error" :closable="false">{{ store.error }}</Message>
  <StateView v-if="store.loading && !store.templates.length" kind="loading" title="Rollen werden geladen …" />
  <MasterDetail v-else :open="open" :split="split" list-label="Rollen">
    <template #list>
      <EntryList v-for="group in groups" :key="group.title" :title="group.title" :entries="group.entries" :active-key="activeKey" />
    </template>
    <template #detail>
      <RoleDetail v-if="store.draft" />
      <StateView v-else-if="!open" kind="empty" title="Rolle auswählen" message="Links stehen alle Rollen. Rechts siehst du dann, was sie erlauben und wer sie hat." />
      <StateView v-else-if="!store.error" kind="loading" title="Rolle wird geladen …" />
    </template>
  </MasterDetail>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'
import Message from 'primevue/message'
import StateView from '@/components/common/StateView.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import PageBackLink from '@/components/layout/PageBackLink.vue'
import RoleDetail from '@/components/rights/organisms/RoleDetail.vue'
import EntryList, { type ListEntry } from '@/components/settings/molecules/EntryList.vue'
import MasterDetail from '@/components/settings/molecules/MasterDetail.vue'
import { useMobile } from '@/composables/useMobile'
import { useAdminStore } from '@/stores/admin'
import { useAuthStore } from '@/stores/auth'
import { usePermissionCatalogStore } from '@/stores/permissionCatalog'
import { useRoleTemplatesStore } from '@/stores/roleTemplates'
import type { RoleTemplate } from '@/types/role-templates'

const route = useRoute()
const router = useRouter()
const store = useRoleTemplatesStore()
const catalog = usePermissionCatalogStore()
const admin = useAdminStore()
const auth = useAuthStore()
const { isMobile } = useMobile(1024)
const { isMobile: narrow } = useMobile(900)

const split = computed(() => !narrow.value)
const roleParam = computed(() => String(route.params.roleId ?? ''))
const open = computed(() => roleParam.value !== '')
const activeKey = computed(() => roleParam.value)
const canCreate = computed(() => auth.hasPerm('departments.add_roletemplate') && auth.hasPerm('auth.add_group'))
const ready = ref(false)

function entryOf(template: RoleTemplate): ListEntry {
  return {
    key: String(template.id),
    to: `/settings/roles/${template.id}`,
    title: template.name,
    subtitle: template.description,
    icon: template.scope === 'organization' ? 'pi pi-building' : 'pi pi-id-card',
  }
}

const groups = computed(() => {
  const active = store.templates.filter(row => !row.is_archived)
  return [
    { title: 'Je Abteilung', entries: active.filter(row => row.scope !== 'organization').map(entryOf) },
    { title: 'Ganze Organisation', entries: active.filter(row => row.scope === 'organization').map(entryOf) },
    { title: 'Archiviert', entries: store.templates.filter(row => row.is_archived).map(entryOf) },
  ].filter(group => group.entries.length)
})

function show(param: string) {
  if (!param) return store.close()
  if (param === 'neu') return canCreate.value ? store.startNew() : router.replace('/settings/roles')
  // Already open after creating or copying; loading again would drop what was changed since.
  if (store.selectedId === Number(param)) return
  return store.select(Number(param))
}

/** A new or copied role gets its own address. */
watch(() => store.selectedId, (id) => {
  if (id !== null && String(id) !== roleParam.value) void router.replace(`/settings/roles/${id}`)
})
watch(roleParam, (param) => { if (ready.value && route.name === 'settings-roles') void show(param) })

onMounted(async () => {
  void catalog.load()
  // Who has a role comes from the list of people, if this account may see it.
  if (auth.hasPerm('users.view_customuser')) void admin.fetchAllUsers().catch(() => undefined)
  store.close()
  await store.load()
  ready.value = true
  void show(roleParam.value)
})
</script>
