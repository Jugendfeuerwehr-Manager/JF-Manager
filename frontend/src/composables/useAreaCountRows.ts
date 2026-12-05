import { computed, ref, watch, type Ref } from 'vue'
import { positionKey, useStocktakingStore } from '@/stores/stocktaking'
import type { CatalogArticle, SizeRow, StockCountArea } from '@/types/stocktaking'

/**
 * Articles and sizes to count at one location: everything the ledger expects
 * there, all other sizes of those articles, and articles the helper added.
 */
export function useAreaCountRows(area: Ref<StockCountArea | null>) {
  const store = useStocktakingStore()
  const extraItems = ref<number[]>([])

  const articles = computed<CatalogArticle[]>(() => {
    const ids = [...new Set([...store.positions.map(p => p.item), ...extraItems.value])]
    return ids
      .map(id => store.catalog[id])
      .filter((article): article is CatalogArticle => Boolean(article))
      .sort((a, b) => a.name.localeCompare(b.name, 'de'))
  })

  const expectedByKey = computed(() => {
    const map: Record<string, number | null> = {}
    for (const p of store.positions) map[positionKey(p.location, p.item, p.item_variant)] = p.expected
    return map
  })

  const countedByByKey = computed(() => {
    const map: Record<string, string | null> = {}
    for (const p of store.positions) map[positionKey(p.location, p.item, p.item_variant)] = p.counted_by_name
    return map
  })

  function rowsFor(article: CatalogArticle): SizeRow[] {
    const location = area.value?.location ?? 0
    const make = (variant: { id: number; label: string } | null): SizeRow => {
      const key = positionKey(location, article.item, variant?.id ?? null)
      const expected = expectedByKey.value[key]
      return {
        key,
        label: variant ? variant.label : 'Menge',
        value: store.countedFor(key),
        hint: expected !== null && expected !== undefined ? `Soll ${expected}` : '',
        location,
        item: variant ? null : article.item,
        item_variant: variant?.id ?? null,
      }
    }
    if (!article.is_variant_parent) return [make(null)]
    return article.variants.map(variant => make(variant))
  }

  function addArticle(itemId: number) {
    if (!extraItems.value.includes(itemId)) extraItems.value.push(itemId)
  }

  async function load() {
    extraItems.value = []
    if (!area.value) return
    await store.loadPositions({ location: area.value.location })
    await store.loadCatalog(store.positions.map(p => p.item))
  }

  watch(extraItems, ids => void store.loadCatalog(ids), { deep: true })

  return { articles, rowsFor, expectedByKey, countedByByKey, addArticle, load }
}
