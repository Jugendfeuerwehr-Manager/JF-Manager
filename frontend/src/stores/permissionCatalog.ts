import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { permissionCatalogApi } from '@/api/permission-catalog'
import type { PermissionCatalog } from '@/types/permission-catalog'
import { getApiErrorMessage } from '@/utils/apiError'
import { indexCatalog, rightTitle } from '@/utils/permissionMatrix'

/** The plain-language permission catalogue, loaded once per session. */
export const usePermissionCatalogStore = defineStore('permissionCatalog', () => {
  const catalog = ref<PermissionCatalog | null>(null)
  const loading = ref(false)
  const error = ref<string | null>(null)
  const index = computed(() => indexCatalog(catalog.value))

  async function load(force = false) {
    if (catalog.value && !force) return
    loading.value = true
    error.value = null
    try {
      catalog.value = (await permissionCatalogApi.get()).data
    } catch (e) {
      error.value = getApiErrorMessage(e, 'Der Rechtekatalog konnte nicht geladen werden.')
    } finally {
      loading.value = false
    }
  }

  const title = (name: string) => rightTitle(name, index.value)

  return { catalog, loading, error, index, load, title }
})
