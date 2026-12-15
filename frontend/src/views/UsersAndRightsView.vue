<template>
  <AppPage class="users-rights">
    <OverviewHeader title="Benutzer & Rechte" subtitle="Wer sich anmelden darf, in welcher Abteilung mit welcher Rolle – und was das konkret erlaubt." />

    <Tabs :value="activeTab" @update:value="selectTab">
      <TabList>
        <Tab v-for="tab in tabs" :key="tab.key" :value="tab.key">
          <i :class="tab.icon" class="mr-2" aria-hidden="true" />{{ tab.label }}
        </Tab>
      </TabList>
      <TabPanels>
        <TabPanel value="users">
          <UsersPanel v-if="canManageUsers" />
          <DelegatedRightsPanel v-else />
        </TabPanel>
        <TabPanel v-if="canManageUsers" value="departments">
          <DepartmentsPanel />
        </TabPanel>
        <TabPanel v-if="canSeeTemplates" value="templates">
          <RoleTemplateEditor />
        </TabPanel>
      </TabPanels>
    </Tabs>
  </AppPage>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Tab from 'primevue/tab'
import TabList from 'primevue/tablist'
import TabPanel from 'primevue/tabpanel'
import TabPanels from 'primevue/tabpanels'
import Tabs from 'primevue/tabs'
import DepartmentsPanel from '@/components/admin/organisms/DepartmentsPanel.vue'
import UsersPanel from '@/components/admin/organisms/UsersPanel.vue'
import AppPage from '@/components/layout/AppPage.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import DelegatedRightsPanel from '@/components/rights/organisms/DelegatedRightsPanel.vue'
import RoleTemplateEditor from '@/components/rights/organisms/RoleTemplateEditor.vue'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

const canManageUsers = computed(() => auth.hasPerm('users.view_customuser'))
const canSeeTemplates = computed(() => auth.hasPerm('departments.view_roletemplate'))

const tabs = computed(() => [
  { key: 'users', label: 'Benutzer', icon: 'pi pi-users', show: true },
  { key: 'departments', label: 'Abteilungen', icon: 'pi pi-building', show: canManageUsers.value },
  { key: 'templates', label: 'Rollenvorlagen', icon: 'pi pi-id-card', show: canSeeTemplates.value },
].filter(tab => tab.show))

/** `?tab=departments` or `?tab=templates` opens that tab directly. */
const activeTab = computed(() => {
  const wanted = String(route.query.tab ?? 'users')
  return tabs.value.some(tab => tab.key === wanted) ? wanted : 'users'
})

function selectTab(value: string | number) {
  const tab = String(value)
  void router.replace({ query: { ...route.query, tab: tab === 'users' ? undefined : tab } })
}
</script>
