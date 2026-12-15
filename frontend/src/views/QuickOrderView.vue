<template>
  <AppPage class="quick-order-wrapper">
    <OverviewHeader title="Schnellbestellung" subtitle="Häufig bestellte Artikel schnell bestellen" :back-to="{ name: 'orders' }" back-label="Bestellungen" />
    <QuickOrder
      @success="handleSuccess"
      @cancel="handleCancel"
    />
  </AppPage>
</template>

<script setup lang="ts">
import AppPage from '@/components/layout/AppPage.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import { useRouter } from 'vue-router'
import { useToast } from 'primevue/usetoast'
import QuickOrder from '@/components/orders/QuickOrderView.vue'

const router = useRouter()
const toast = useToast()

function handleSuccess(orderId: number) {
  toast.add({
    severity: 'success',
    summary: 'Erfolg',
    detail: 'Schnellbestellung wurde erstellt',
    life: 3000
  })
  
  // Navigate to order detail
  router.push(`/orders/${orderId}`)
}

function handleCancel() {
  router.push('/orders')
}
</script>

<style scoped>
</style>
