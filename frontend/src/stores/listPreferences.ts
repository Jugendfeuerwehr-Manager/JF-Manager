import { defineStore } from 'pinia'
import { ref } from 'vue'
import { listPreferencesApi } from '@/api/listPreferences'
import type { ListPreferenceData, ListPreferenceView } from '@/types/listPreferences'
import { cachedLoader } from '@/utils/responseCache'

export const useListPreferencesStore = defineStore('listPreferences', () => {
  const saveError = ref(false)

  /** Saved settings, or none when nothing is stored or loading fails (the list still works). */
  async function load(view: ListPreferenceView, department: number | null): Promise<ListPreferenceData> {
    let preferences: ListPreferenceData = {}
    // One loader per call: two lists asking at the same time must not get each other's settings.
    const loadPreferences = cachedLoader({
      name: 'listPreferences',
      request: () => listPreferencesApi.get(view, department),
      apply: (data) => { preferences = data.data ?? {} },
      key: () => ({ view, department }),
    })
    try {
      await loadPreferences()
      return preferences
    } catch {
      return {}
    }
  }

  async function save(view: ListPreferenceView, department: number | null, data: ListPreferenceData) {
    try {
      await listPreferencesApi.save(view, department, data)
      saveError.value = false
    } catch {
      saveError.value = true
    }
  }

  return { saveError, load, save }
})
