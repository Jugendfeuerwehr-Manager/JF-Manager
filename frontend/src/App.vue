<script setup lang="ts">
import { watch } from 'vue'
import { RouterView } from 'vue-router'
import Toast from 'primevue/toast'
import AppConfirmDialog from '@/components/common/AppConfirmDialog.vue'
import { useAppSettings } from '@/composables/useAppSettings'

import { useAuthStore } from '@/stores/auth'
import { useDevicePushStore } from '@/stores/devicePush'
import StepUpDialog from '@/components/security/StepUpDialog.vue'
import FileViewer from '@/components/common/FileViewer.vue'
import NavigationProgress from '@/components/common/NavigationProgress.vue'

const auth = useAuthStore()
const devicePush = useDevicePushStore()
// The subscription outlives app restarts and expired sessions (issue 51); only an
// explicit logout ends it. Signing in brings it back for the same account (issue 132)
// and drops it for another one.
watch(() => auth.user?.id, (userId) => {
  if (userId === undefined) return
  void devicePush.restore(userId)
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
