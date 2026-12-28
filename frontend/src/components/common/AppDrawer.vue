<script setup lang="ts">
/**
 * PrimeVue's Drawer, closed by "back" on a phone like every other overlay.
 * All props, events and slots of the Drawer work here as well.
 */
import { computed } from 'vue'
import Drawer from 'primevue/drawer'
import { useBackToClose } from '@/composables/useBackToClose'
import { useMobile } from '@/composables/useMobile'

const visible = defineModel<boolean>('visible', { default: false })
const { isMobile } = useMobile()

useBackToClose(computed(() => isMobile.value && visible.value), () => { visible.value = false })
</script>

<template>
  <Drawer v-model:visible="visible">
    <template v-for="(_, name) in $slots" :key="name" #[name]="slotProps">
      <slot :name="name" v-bind="slotProps ?? {}" />
    </template>
  </Drawer>
</template>
