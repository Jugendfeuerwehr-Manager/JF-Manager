<template>
  <div class="settings-section">
    <div class="flex flex-column gap-4">
      <MemberSettingsForm
        :settings="settingsStore.member"
        :can-edit="settingsStore.canChangeCategory('member')"
        :saving="settingsStore.loading"
        @save="handleSave"
      />
      <GroupPolicyCard v-if="authStore.hasPerm('members.view_group')" />
      <SettingsCategoryCard
        v-if="cardFieldsStore.canEdit || !cardFieldsStore.overview"
        title="Handykarten"
        description="Welche ein oder zwei Angaben am Handy unter dem Namen stehen, für alle oder je Abteilung."
        icon="pi pi-mobile"
      >
        <MemberCardFieldsForm />
      </SettingsCategoryCard>
      <MemberSyncJobsCard :can-edit="settingsStore.canChangeCategory('member')" />
      <StatusesManager :can-edit="settingsStore.canChangeCategory('member')" />
      <MemberFieldsManager />
      <EventTypesManager :can-edit="settingsStore.canChangeCategory('member')" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { useToast } from 'primevue/usetoast'
import { useSettingsStore } from '@/stores/settings'
import { useAuthStore } from '@/stores/auth'
import { useMemberCardFieldsStore } from '@/stores/memberCardFields'
import SettingsCategoryCard from '../../atoms/SettingsCategoryCard.vue'
import MemberCardFieldsForm from '@/components/members/molecules/MemberCardFieldsForm.vue'
import MemberSettingsForm from '../../molecules/MemberSettingsForm.vue'
import GroupPolicyCard from '../../molecules/GroupPolicyCard.vue'
import MemberSyncJobsCard from '../../molecules/MemberSyncJobsCard.vue'
import StatusesManager from '../../molecules/StatusesManager.vue'
import MemberFieldsManager from '../../molecules/MemberFieldsManager.vue'
import EventTypesManager from '../../molecules/EventTypesManager.vue'
import type { MemberSettings } from '@/types/settings'
import { getApiErrorMessage } from '@/utils/apiError'

const settingsStore = useSettingsStore()
const authStore = useAuthStore()
const cardFieldsStore = useMemberCardFieldsStore()
const toast = useToast()

onMounted(async () => {
  if (!settingsStore.member) {
    try {
      await settingsStore.fetchCategorySettings('member')
    } catch (err) {
      toast.add({ severity: 'error', summary: 'Fehler', detail: getApiErrorMessage(err, 'Einstellungen konnten nicht geladen werden'), life: 8000 })
    }
  }
})

async function handleSave(data: Partial<MemberSettings>) {
  try {
    await settingsStore.updateMember(data)
    toast.add({ severity: 'success', summary: 'Erfolgreich', detail: 'Mitglieder Einstellungen gespeichert', life: 3000 })
  } catch (err) {
    toast.add({ severity: 'error', summary: 'Fehler', detail: getApiErrorMessage(err, 'Fehler beim Speichern'), life: 8000 })
  }
}
</script>
