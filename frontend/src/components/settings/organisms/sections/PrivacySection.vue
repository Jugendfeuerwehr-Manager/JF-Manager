<template>
  <div class="settings-section">

    <Message v-if="privacyStore.legalError" severity="error" :closable="false">{{ privacyStore.legalError }}</Message>
    <ProgressSpinner v-if="privacyStore.legalLoading && !privacyStore.legalPages.length" />
    <Tabs v-else v-model:value="activeTab">
      <TabList>
        <Tab v-for="page in privacyStore.legalPages" :key="page.kind" :value="page.kind">{{ page.label }}</Tab>
        <Tab value="consents">Einwilligungsarten</Tab>
        <Tab value="retention">Aufbewahrung und Verschlüsselung</Tab>
      </TabList>
      <TabPanels>
        <TabPanel value="consents">
          <ConsentKindsEditor :can-edit="settingsStore.canChangeCategory('privacy')" />
        </TabPanel>
        <TabPanel value="retention">
          <ConfigurationSection kind="privacy" embedded />
        </TabPanel>
        <TabPanel v-for="page in privacyStore.legalPages" :key="page.kind" :value="page.kind">
          <LegalPageEditor
            :page="page"
            :versions="privacyStore.versions[page.kind] ?? []"
            :can-edit="settingsStore.canChangeCategory('privacy')"
            :saving="privacyStore.legalSaving"
            @save="data => handleSave(page.kind, data)"
            @publish="data => handlePublish(page.kind, data)"
          />
        </TabPanel>
      </TabPanels>
    </Tabs>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { useToast } from 'primevue/usetoast'
import Message from 'primevue/message'
import ProgressSpinner from 'primevue/progressspinner'
import Tab from 'primevue/tab'
import TabList from 'primevue/tablist'
import TabPanel from 'primevue/tabpanel'
import TabPanels from 'primevue/tabpanels'
import Tabs from 'primevue/tabs'
import LegalPageEditor from '@/components/privacy/organisms/LegalPageEditor.vue'
import ConsentKindsEditor from '@/components/privacy/organisms/ConsentKindsEditor.vue'
import ConfigurationSection from './ConfigurationSection.vue'
import { usePrivacyStore } from '@/stores/privacy'
import { useSettingsStore } from '@/stores/settings'
import type { LegalPageKind } from '@/types/privacy'

const privacyStore = usePrivacyStore()
const settingsStore = useSettingsStore()
const toast = useToast()
const activeTab = ref<LegalPageKind | 'consents' | 'retention'>('imprint')

onMounted(async () => {
  await privacyStore.fetchLegalPages()
  await privacyStore.fetchVersions('imprint')
})

watch(activeTab, tab => {
  if (tab !== 'retention' && tab !== 'consents' && !privacyStore.versions[tab]) void privacyStore.fetchVersions(tab)
})

async function handleSave(kind: LegalPageKind, data: { draft_title: string, draft_body: string }) {
  if (await privacyStore.saveDraft(kind, data)) {
    toast.add({ severity: 'success', summary: 'Gespeichert', detail: 'Entwurf gespeichert', life: 3000 })
  }
}

async function handlePublish(kind: LegalPageKind, data: { draft_title: string, draft_body: string, change_note: string }) {
  // Publishing always freezes what the editor shows, so save the draft first.
  if (!(await privacyStore.saveDraft(kind, { draft_title: data.draft_title, draft_body: data.draft_body }))) return
  if (await privacyStore.publish(kind, data.change_note)) {
    toast.add({ severity: 'success', summary: 'Veröffentlicht', detail: 'Neue Version ist öffentlich', life: 3000 })
  }
}
</script>
