<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import Button from 'primevue/button'
import AppDialog from '@/components/common/AppDialog.vue'
import InstallSteps from '@/components/install/molecules/InstallSteps.vue'
import { useAuthStore } from '@/stores/auth'
import { detectInstallTarget } from '@/utils/installGuide'
import { pwaSupported, standalone } from '@/utils/pwa'

/**
 * Shows once per account and device type how to install the app. The installed app marks its device
 * type as well, so the browser on the same device does not ask again.
 */
const auth = useAuthStore()
const visible = ref(false)

const { device } = detectInstallTarget()

function remember() {
  void auth.updateProfile({ install_guide_seen: [device] }).catch(() => { /* shown again next time */ })
}

onMounted(() => {
  if (!pwaSupported || !auth.user) return
  if (auth.user.install_guide_seen?.includes(device)) return
  if (standalone.value) remember()
  else visible.value = true
})
// Only closing counts: a reload right after signing in must not use up the one time.
watch(visible, (open) => { if (!open) remember() })
watch(standalone, (installed) => { if (installed) visible.value = false })
</script>

<template>
  <AppDialog kind="short" v-model:visible="visible" header="JF-Manager als App nutzen" :style="{ width: 'min(30rem, calc(100vw - 2rem))' }">
    <p class="lead">Mit eigenem Symbol und Mitteilungen auf diesem Gerät.</p>
    <InstallSteps />
    <template #footer>
      <span class="hint">Die Anleitung findest du später im Profil.</span>
      <Button label="Schließen" severity="secondary" class="touch" @click="visible = false" />
    </template>
  </AppDialog>
</template>

<style scoped>
.lead { margin: 0 0 var(--jf-space-2); line-height: 1.5; }
.hint { flex: 1; font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
.touch { min-height: 44px; flex: none; }
</style>
