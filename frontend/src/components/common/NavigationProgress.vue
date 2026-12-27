<template>
  <div v-if="navigationPending" class="navigation-progress" role="progressbar" aria-label="Seite wird geladen"></div>
</template>

<script setup lang="ts">
import { navigationPending } from '@/router/navigationProgress'
</script>

<style scoped>
.navigation-progress { position: fixed; inset: 0 0 auto; z-index: 2000; height: 3px; overflow: hidden; }
.navigation-progress::after { content: ''; display: block; width: 40%; height: 100%; border-radius: 0 3px 3px 0; background: var(--jf-color-primary); animation: navigation-progress 1.1s ease-in-out infinite; }
@keyframes navigation-progress { from { transform: translateX(-100%); } to { transform: translateX(250%); } }
</style>
