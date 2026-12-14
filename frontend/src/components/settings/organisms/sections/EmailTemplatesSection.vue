<template>
  <div class="settings-section">
    <Tabs :value="activeTab" @update:value="selectTab">
      <TabList>
        <Tab value="content">Inhaltsvorlagen</Tab>
        <Tab value="layouts">Layout-Vorlagen</Tab>
      </TabList>
      <TabPanels>
        <TabPanel value="content">
          <EmailTemplatesView />
        </TabPanel>
        <TabPanel value="layouts">
          <EmailLayoutTemplatesView />
        </TabPanel>
      </TabPanels>
    </Tabs>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Tabs from 'primevue/tabs'
import Tab from 'primevue/tab'
import TabList from 'primevue/tablist'
import TabPanels from 'primevue/tabpanels'
import TabPanel from 'primevue/tabpanel'
import EmailTemplatesView from '../EmailTemplatesView.vue'
import EmailLayoutTemplatesView from '../EmailLayoutTemplatesView.vue'

const router = useRouter()
const route = useRoute()

/** The tab lives in the URL so the editors can link back to it. */
const activeTab = computed(() => (route.query.tab === 'layouts' ? 'layouts' : 'content'))
function selectTab(value: string | number) {
  void router.replace({ query: value === 'layouts' ? { tab: 'layouts' } : {} })
}
</script>
