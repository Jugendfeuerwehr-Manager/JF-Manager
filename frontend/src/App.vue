<script setup lang="ts">
import { watch } from 'vue'
import { RouterView } from 'vue-router'
import Toast from 'primevue/toast'
import AppConfirmDialog from '@/components/common/AppConfirmDialog.vue'
import { useAppSettings } from '@/composables/useAppSettings'

import { useAuthStore } from '@/stores/auth'
import { discardForeignDevicePush } from '@/utils/pwa'
import StepUpDialog from '@/components/security/StepUpDialog.vue'
import FileViewer from '@/components/common/FileViewer.vue'
import NavigationProgress from '@/components/common/NavigationProgress.vue'

const auth = useAuthStore()
// The subscription outlives app restarts and expired sessions (#51); only an
// explicit logout ends it. Another account signing in here drops the old one.
watch(() => auth.user?.id, (userId) => {
  if (userId === undefined) return
  void discardForeignDevicePush(userId).catch(() => {})
}, { immediate: true })

const { websiteTitle, setDocumentTitle } = useAppSettings()

// Update document title when website title changes
watch(websiteTitle, () => {
  setDocumentTitle()
}, { immediate: true })
</script>

<template>
  <NavigationProgress />
  <Toast />
  <AppConfirmDialog />
  <StepUpDialog v-if="auth.isAuthenticated" />
  <FileViewer v-if="auth.isAuthenticated" />
  <RouterView />
</template>

<style>
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

body {
  font-family: var(--font-family);
  background: var(--p-surface-ground);
  color: var(--p-text-color);
}

#app {
  min-height: 100vh;
}
</style>
