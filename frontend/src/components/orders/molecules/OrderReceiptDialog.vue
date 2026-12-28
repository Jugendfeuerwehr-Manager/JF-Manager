<template>
  <AppDialog :visible="visible" kind="short" header="Wareneingang buchen" :style="{ width: '26rem' }" @update:visible="cancel">
    <label for="order-receipt-location">Lagerort für die Lieferung *</label>
    <p v-if="legacyCount" class="text-sm">
      {{ legacyCount }} Altartikel ohne Inventarverknüpfung: Für diese wird kein Bestand gebucht.
    </p>
    <Select
      v-model="locationId"
      label-id="order-receipt-location"
      :options="locations"
      option-label="name"
      option-value="id"
      placeholder="Lagerort wählen"
      class="w-full mt-2"
    />
    <template #footer>
      <Button label="Abbrechen" severity="secondary" text @click="cancel" />
      <Button label="Eingang buchen" :disabled="!locationId" @click="confirm" />
    </template>
  </AppDialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import Button from 'primevue/button'
import Select from 'primevue/select'
import AppDialog from '@/components/common/AppDialog.vue'
import { useInventoryStore } from '@/stores/inventory'

/** Asks where a delivery is stored before an order becomes "received". The caller loads the locations. */
interface Props {
  /** Items without a link to the inventory; nothing is booked for them. */
  legacyCount: number
}

defineProps<Props>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ confirm: [locationId: number]; cancel: [] }>()

const inventoryStore = useInventoryStore()
const locationId = ref<number | null>(null)
const locations = computed(() => inventoryStore.locations.filter(location => !location.is_member))

watch(visible, (open) => {
  if (open) locationId.value = null
})

function cancel() {
  visible.value = false
  emit('cancel')
}

function confirm() {
  if (!locationId.value) return
  visible.value = false
  emit('confirm', locationId.value)
}
</script>
