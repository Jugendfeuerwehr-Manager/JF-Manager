<template>
  <div class="evidence">
    <h1>Meine Nachweise</h1>
    <OwnEvidencePanel portal />
  </div>
</template>

<script setup lang="ts">
import OwnEvidencePanel from '@/components/own/OwnEvidencePanel.vue'
</script>

<style scoped>
.evidence { display: grid; gap: 16px; }
h1 { margin: 0; font-size: 1.375rem; }
</style>
