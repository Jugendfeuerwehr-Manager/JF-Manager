<template>
  <AppPage class="admin-view">
    <OverviewHeader title="Benutzerverwaltung" subtitle="Benutzer, Gruppen und Berechtigungen verwalten" />

    <p v-if="!authStore.hasPerm('users.change_customuser')" role="status" class="read-only-note">Lesemodus: Für Änderungen sind die jeweiligen Verwaltungsrechte erforderlich.</p>

    <TabView v-model:activeIndex="activeTab" lazy>
      <TabPanel value="0">
        <template #header>
          <i class="pi pi-users mr-2" />
          <span>Benutzer</span>
        </template>
        <UsersPanel />
      </TabPanel>

      <TabPanel value="1">
        <template #header>
          <i class="pi pi-lock mr-2" />
          <span>Gruppen &amp; Berechtigungen</span>
        </template>
        <GroupsPanel />
      </TabPanel>

      <TabPanel value="2">
        <template #header>
          <i class="pi pi-building mr-2" />
          <span>Abteilungen</span>
        </template>
        <DepartmentsPanel />
      </TabPanel>
    </TabView>

  </AppPage>
</template>

<script setup lang="ts">
import AppPage from '@/components/layout/AppPage.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import { ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
const authStore = useAuthStore()
const route = useRoute()
const router = useRouter()

/** `?tab=departments` opens the departments tab directly, e.g. from the lists module. */
const TABS = ['users', 'groups', 'departments'] as const
const activeTab = ref(Math.max(0, TABS.indexOf(route.query.tab as (typeof TABS)[number])))
watch(activeTab, (index) => {
  router.replace({ query: { ...route.query, tab: index ? TABS[index] : undefined } })
})
import TabView from 'primevue/tabview'
import TabPanel from 'primevue/tabpanel'
import UsersPanel from '@/components/admin/organisms/UsersPanel.vue'
import GroupsPanel from '@/components/admin/organisms/GroupsPanel.vue'
import DepartmentsPanel from '@/components/admin/organisms/DepartmentsPanel.vue'
</script>

<style scoped>
.read-only-note {
  margin: 0;
  color: var(--jf-color-text-muted);
}
</style>
