const INVENTORY_TABS = ['overview', 'lending', 'loans', 'stock', 'items', 'locations', 'categories', 'history', 'orders'] as const
export type InventoryTab = (typeof INVENTORY_TABS)[number]

export function isInventoryTab(value: unknown): value is InventoryTab {
  return (INVENTORY_TABS as readonly unknown[]).includes(value)
}

/** Address of a part of the inventory. */
export function inventoryPath(tab: InventoryTab): string {
  if (tab === 'overview') return '/inventory'
  return tab === 'orders' ? '/orders' : `/inventory/${tab}`
}
