<template>
  <!-- PDFs nur über pdf.js (wie die Dateivorschau der App); ein abgeschotteter iframe zeigt im Browser kein PDF an. -->
  <PdfPages v-if="pdf && blob" :data="blob" />
  <img v-else-if="!pdf" :src="resolved" referrerpolicy="no-referrer" />
</template>
<script setup lang="ts">
import { toRef } from 'vue'
import PdfPages from '@/components/common/PdfPages.vue'
import { usePrivateMediaFile } from '@/composables/usePrivateMedia'
const props = defineProps<{ src?: string | null; pdf?: boolean }>()
const { url: resolved, blob } = usePrivateMediaFile(toRef(props, 'src'), props.pdf)
</script>
