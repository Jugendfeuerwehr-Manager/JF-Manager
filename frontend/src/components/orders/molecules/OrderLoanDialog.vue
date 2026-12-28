<template>
  <AppDialog :visible="visible" kind="short" header="Ausleihe anlegen?" :style="{ width: '29rem' }" @update:visible="cancel">
    <p>Sollen die ausgegebenen Artikel als Ausleihe für das Mitglied gebucht werden?</p>
    <p v-if="legacyCount" class="text-sm">
      {{ legacyCount }} Altartikel ohne Inventarverknüpfung können nicht automatisch ausgeliehen werden.
    </p>
    <p v-if="missingReceiptCount" class="text-sm">
      Für {{ missingReceiptCount }} Artikel fehlt ein gebuchter Wareneingang. Die automatische Ausleihe ist für diese Artikel nicht möglich.
    </p>
    <template #footer>
      <Button label="Abbrechen" severity="secondary" text @click="cancel" />
      <Button label="Nur Status ändern" severity="secondary" outlined @click="confirm(false)" />
      <Button label="Ausleihe anlegen" :disabled="missingReceiptCount > 0" @click="confirm(true)" />
    </template>
  </AppDialog>
</template>

<script setup lang="ts">
import Button from 'primevue/button'
import AppDialog from '@/components/common/AppDialog.vue'

/** Asks whether handing out an order also creates a loan for the member. */
interface Props {
  /** Items without a link to the inventory; they cannot be lent. */
  legacyCount: number
  /** Items without a booked receipt; they block the loan. */
  missingReceiptCount: number
}

defineProps<Props>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ confirm: [createLoan: boolean]; cancel: [] }>()

function cancel() {
  visible.value = false
  emit('cancel')
}

function confirm(createLoan: boolean) {
  visible.value = false
  emit('confirm', createLoan)
}
</script>
