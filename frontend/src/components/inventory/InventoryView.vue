<template>
  <AppPage class="inventory-view">
    <OverviewHeader :title="title.title" :subtitle="title.subtitle">
      <template v-if="showsStock" #meta>
        <span class="inventory-meta">{{ totalStock }} Teile im Bestand · {{ itemsOnLoan }} ausgegeben</span>
      </template>
      <template v-if="showsStock" #actions>
        <Button label="Rücknahme" icon="pi pi-replay" severity="secondary" outlined @click="showQuickReturnDialog = true" />
        <Button v-if="tab !== 'lending'" label="Ausgeben" icon="pi pi-user-plus" @click="open('lending')" />
      </template>
    </OverviewHeader>

    <EquipmentExplainer v-if="showEquipmentHint" current="clothing" class="inventory-explainer" />
    <InventoryContextBar v-if="showsStock" />

    <AreaTabs />

    <InventoryDashboard v-if="tab === 'overview'" @navigate="open" />
    <LendingWorkbench v-else-if="tab === 'lending'" />
    <MemberLoansList v-else-if="tab === 'loans'" />
    <StockOverview v-else-if="tab === 'stock'" />
    <ItemsManagement v-else-if="tab === 'items'" />
    <LocationFileBrowser v-else-if="tab === 'locations'" />
    <CategoriesManagement v-else-if="tab === 'categories'" />
    <TransactionsHistory v-else-if="tab === 'history'" />
    <InventoryOrdersTab v-else-if="tab === 'orders'" />

    <!-- Global Transaction Dialog -->
    <TransactionDialog
      v-model="showTransactionDialog"
      @success="onTransactionSuccess"
    />

    <!-- Quick Return Dialog -->
    <QuickReturnDialog
      v-model="showQuickReturnDialog"
      @success="onTransactionSuccess"
    />

  </AppPage>
</template>

<script setup lang="ts">
import AppPage from '@/components/layout/AppPage.vue'
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import AreaTabs from '@/components/layout/AreaTabs.vue'
import InventoryContextBar from './molecules/InventoryContextBar.vue'
import Button from 'primevue/button'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import EquipmentExplainer from '@/components/equipment/EquipmentExplainer.vue'
import { moduleEnabled } from '@/composables/useClientConfiguration'

// Organisms
import MemberLoansList from '@/components/inventory/organisms/MemberLoansList.vue'
import StockOverview from '@/components/inventory/organisms/StockOverview.vue'
import ItemsManagement from '@/components/inventory/organisms/ItemsManagement.vue'
import LocationFileBrowser from '@/components/inventory/organisms/LocationFileBrowser.vue'
import CategoriesManagement from '@/components/inventory/organisms/CategoriesManagement.vue'
import TransactionsHistory from '@/components/inventory/organisms/TransactionsHistory.vue'
import TransactionDialog from '@/components/inventory/molecules/TransactionDialog.vue'
import QuickReturnDialog from '@/components/inventory/molecules/QuickReturnDialog.vue'
import InventoryDashboard from '@/components/inventory/organisms/InventoryDashboard.vue'
import LendingWorkbench from '@/components/inventory/organisms/LendingWorkbench.vue'
import InventoryOrdersTab from '@/components/inventory/organisms/InventoryOrdersTab.vue'

import { useAuthStore } from '@/stores/auth'
import { useInventoryStore } from '@/stores/inventory'
import { inventoryPath, isInventoryTab, type InventoryTab } from '@/utils/inventoryPages'
import { useToast } from 'primevue/usetoast'
import { getApiErrorMessage } from '@/utils/apiError'

const router = useRouter()
/** Wer auch Geräte & PSA sieht, bekommt den Hinweis, was in welchen Bereich gehört. */
const authStore = useAuthStore()
const showEquipmentHint = computed(() => authStore.hasPerm('equipment.view_asset') && moduleEnabled('equipment'))
const toast = useToast()
const inventoryStore = useInventoryStore()
/** The orders are open to accounts without the inventory; the rest of the page belongs to it. */
const auth = useAuthStore()
const mayViewItems = computed(() => auth.hasPerm('inventory.view_item'))
const showsStock = computed(() => mayViewItems.value && props.tab !== 'orders')

const TITLES: Record<InventoryTab, { title: string; subtitle: string }> = {
  overview: { title: 'Inventar', subtitle: 'Bestand, Ausgabe und Rücknahme von Material' },
  lending: { title: 'Ausgabe', subtitle: 'Material an Mitglieder ausgeben' },
  loans: { title: 'Ausgegeben', subtitle: 'Was Mitglieder gerade haben' },
  stock: { title: 'Bestand', subtitle: 'Was wo liegt' },
  orders: { title: 'Bestellungen', subtitle: 'Bestellungen für Mitglieder anlegen und verfolgen' },
  items: { title: 'Stammdaten', subtitle: 'Artikel und ihre Varianten' },
  locations: { title: 'Stammdaten', subtitle: 'Lagerorte und was dort liegt' },
  categories: { title: 'Stammdaten', subtitle: 'Kategorien der Artikel' },
  history: { title: 'Stammdaten', subtitle: 'Alle Buchungen im Bestand' },
}

interface Props {
  tab?: InventoryTab
}
const props = withDefaults(defineProps<Props>(), { tab: 'overview' })

const title = computed(() => TITLES[props.tab])
const showTransactionDialog = ref(false)
const showQuickReturnDialog = ref(false)

// Computed
const totalStock = computed(() => {
  return inventoryStore.stocks.reduce((sum, s) => sum + s.quantity, 0)
})

const itemsOnLoan = computed(() => {
  return inventoryStore.memberLoans.reduce((sum, loan) => sum + loan.total_items, 0)
})

/** The parts of the inventory are pages of their own; the navigation lists them. */
function open(tab: string) {
  if (isInventoryTab(tab)) void router.push(inventoryPath(tab))
}

function onTransactionSuccess() {
  showTransactionDialog.value = false
  showQuickReturnDialog.value = false
  toast.add({
    severity: 'success',
    summary: 'Erfolg',
    detail: 'Transaktion wurde erfolgreich durchgeführt',
    life: 3000
  })
}

onMounted(async () => {
  if (!mayViewItems.value) return
  try {
    await inventoryStore.loadEssentialData()
  } catch (err) {
    toast.add({
      severity: 'error',
      summary: 'Fehler',
      detail: getApiErrorMessage(err, 'Inventardaten konnten nicht geladen werden'),
      life: 8000
    })
  }
})
</script>

<style scoped>
.inventory-meta {
  font-size: var(--jf-text-sm);
  color: var(--jf-color-text-muted);
}
</style>
