import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { libraryCategoriesApi, libraryApi, libraryTagsApi } from '@/api/training'
import type {
  LibraryBlockCategory,
  LibraryBlockCreate,
  LibraryBlockDetail,
  LibraryBlockExportPackage,
  LibraryBlockList,
  LibraryBlockTag,
  LibraryBlockUpdate,
  LibraryBlockUsageSession,
  LibraryFacets,
  LibraryQuery,
  MaterialOption,
} from '@/types/training'
import { getApiErrorMessage } from '@/utils/apiError'

export const useLibraryStore = defineStore('trainingLibrary', () => {
  // ── State ────────────────────────────────────────────────────────────────
  const blocks = ref<LibraryBlockList[]>([])
  const currentBlock = ref<LibraryBlockDetail | null>(null)
  const categories = ref<LibraryBlockCategory[]>([])
  const tags = ref<LibraryBlockTag[]>([])
  const loading = ref(false)
  const saving = ref(false)
  const error = ref<string | null>(null)
  const totalCount = ref(0)
  const facets = ref<LibraryFacets | null>(null)
  // Guards against out-of-order responses while the search is typed.
  let searchGeneration = 0

  // ── Getters ──────────────────────────────────────────────────────────────
  const hasBlocks = computed(() => blocks.value.length > 0)
  const blocksByCategory = computed(() => {
    const map = new Map<number | null, LibraryBlockList[]>()
    for (const b of blocks.value) {
      const key = b.category ?? null
      if (!map.has(key)) map.set(key, [])
      map.get(key)!.push(b)
    }
    return map
  })

  // ── Actions ──────────────────────────────────────────────────────────────
  async function fetchBlocks(params?: Record<string, unknown>) {
    loading.value = true
    error.value = null
    try {
      const response = await libraryApi.list(params)
      blocks.value = response.data.results
      totalCount.value = response.data.count
      return blocks.value
    } catch (e: unknown) {
      error.value = 'Fehler beim Laden der Bibliotheksblöcke'
      throw e
    } finally {
      loading.value = false
    }
  }

  /** List and facet counts for one library search; only the latest search updates the state. */
  async function search(query: LibraryQuery) {
    const generation = ++searchGeneration
    loading.value = true
    error.value = null
    try {
      const [list, counts] = await Promise.all([libraryApi.list(query), libraryApi.facets(query)])
      if (generation !== searchGeneration) return
      blocks.value = list.data.results
      totalCount.value = list.data.count
      facets.value = counts.data
    } catch (e: unknown) {
      if (generation !== searchGeneration) return
      error.value = getApiErrorMessage(e, 'Bausteine konnten nicht geladen werden')
    } finally {
      if (generation === searchGeneration) loading.value = false
    }
  }

  /** Central inventory items for the material list of a library block. */
  async function searchMaterials(query: string): Promise<MaterialOption[]> {
    return (await libraryApi.materialOptions(query)).data
  }

  async function fetchUsages(id: number): Promise<LibraryBlockUsageSession[]> {
    return (await libraryApi.usages(id)).data
  }

  async function createCategory(data: Omit<LibraryBlockCategory, 'id'>) {
    await libraryCategoriesApi.create(data)
    await fetchCategories()
  }

  async function updateCategory(id: number, data: Partial<LibraryBlockCategory>) {
    await libraryCategoriesApi.update(id, data)
    await fetchCategories()
  }

  async function deleteCategory(id: number) {
    await libraryCategoriesApi.delete(id)
    await fetchCategories()
  }

  async function createTag(name: string) {
    await libraryTagsApi.create({ name })
    await fetchTags()
  }

  async function deleteTag(id: number) {
    await libraryTagsApi.delete(id)
    await fetchTags()
  }

  // Does not touch `loading`: that flag belongs to the block list next to the detail view.
  async function fetchBlock(id: number) {
    const response = await libraryApi.get(id)
    currentBlock.value = response.data
    return response.data
  }

  /** All blocks for the export selection; leaves the current search result alone. */
  async function listAllBlocks() {
    return (await libraryApi.list({ limit: 1000, ordering: 'title' })).data.results
  }

  async function createBlock(data: LibraryBlockCreate) {
    saving.value = true
    error.value = null
    try {
      const response = await libraryApi.create(data)
      currentBlock.value = response.data
      const listItem: LibraryBlockList = {
        id: response.data.id,
        export_uuid: response.data.export_uuid,
        title: response.data.title,
        description: response.data.description,
        default_duration_minutes: response.data.default_duration_minutes,
        category: response.data.category?.id ?? null,
        category_name: response.data.category?.name ?? null,
        category_color: response.data.category?.color ?? null,
        tags: response.data.tags,
        color: response.data.color,
        is_public: response.data.is_public,
        source_instance_url: response.data.source_instance_url,
        created_at: response.data.created_at,
        usage_count: 0,
        last_used_date: null,
        media_count: response.data.media.length,
        material_count: response.data.materials.length,
      }
      blocks.value.push(listItem)
      return response.data
    } catch (e: unknown) {
      error.value = 'Fehler beim Erstellen des Bibliotheksblocks'
      throw e
    } finally {
      saving.value = false
    }
  }

  async function updateBlock(id: number, data: LibraryBlockUpdate) {
    saving.value = true
    error.value = null
    try {
      const response = await libraryApi.update(id, data)
      currentBlock.value = response.data
      const idx = blocks.value.findIndex((b) => b.id === id)
      if (idx !== -1) {
        const existing = blocks.value[idx] as LibraryBlockList
        blocks.value[idx] = {
          ...existing,
          title: response.data.title,
          description: response.data.description,
          default_duration_minutes: response.data.default_duration_minutes,
          category: response.data.category?.id ?? null,
          category_name: response.data.category?.name ?? null,
          category_color: response.data.category?.color ?? null,
          tags: response.data.tags,
          color: response.data.color,
          is_public: response.data.is_public,
          material_count: response.data.materials.length,
        }
      }
      return response.data
    } catch (e: unknown) {
      error.value = 'Fehler beim Speichern des Bibliotheksblocks'
      throw e
    } finally {
      saving.value = false
    }
  }

  async function deleteBlock(id: number) {
    loading.value = true
    error.value = null
    try {
      await libraryApi.delete(id)
      blocks.value = blocks.value.filter((b) => b.id !== id)
      if (currentBlock.value?.id === id) currentBlock.value = null
    } catch (e: unknown) {
      error.value = 'Fehler beim Löschen des Bibliotheksblocks'
      throw e
    } finally {
      loading.value = false
    }
  }

  async function uploadImage(id: number, file: File) {
    const response = await libraryApi.uploadImage(id, file)
    // Refresh the block to get updated media list
    if (currentBlock.value?.id === id) {
      await fetchBlock(id)
    }
    return response.data
  }

  async function exportBlocks(ids: number[]) {
    const response = await libraryApi.exportBlocks(ids)
    return response.data
  }

  async function importBlocks(pkg: LibraryBlockExportPackage) {
    saving.value = true
    error.value = null
    try {
      const response = await libraryApi.importBlocks(pkg)
      return response.data
    } catch (e: unknown) {
      error.value = 'Fehler beim Importieren'
      throw e
    } finally {
      saving.value = false
    }
  }

  async function fetchCategories() {
    const response = await libraryCategoriesApi.list()
    categories.value = response.data.results
    return categories.value
  }

  async function fetchTags() {
    const response = await libraryTagsApi.list()
    tags.value = response.data.results
    return tags.value
  }

  function clearCurrentBlock() {
    currentBlock.value = null
  }

  return {
    blocks,
    currentBlock,
    categories,
    tags,
    loading,
    saving,
    error,
    totalCount,
    facets,
    hasBlocks,
    blocksByCategory,
    fetchBlocks,
    search,
    searchMaterials,
    fetchUsages,
    createCategory,
    updateCategory,
    deleteCategory,
    createTag,
    deleteTag,
    fetchBlock,
    listAllBlocks,
    createBlock,
    updateBlock,
    deleteBlock,
    uploadImage,
    exportBlocks,
    importBlocks,
    fetchCategories,
    fetchTags,
    clearCurrentBlock,
  }
})
