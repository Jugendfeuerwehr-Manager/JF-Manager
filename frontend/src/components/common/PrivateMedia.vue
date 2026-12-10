<template>
  <!-- PDFs nur über pdf.js (wie die Dateivorschau der App); ein abgeschotteter iframe zeigt im Browser kein PDF an. -->
  <PdfPages v-if="pdf && resolved" :src="resolved" />
  <img v-else-if="!pdf" :src="resolved" referrerpolicy="no-referrer" />
</template>
<script setup lang="ts">
import { toRef } from 'vue'
import PdfPages from '@/components/common/PdfPages.vue'
import { usePrivateMedia } from '@/composables/usePrivateMedia'
const props = defineProps<{ src?: string | null; pdf?: boolean }>()
const resolved = usePrivateMedia(toRef(props, 'src'), props.pdf)
</script>
