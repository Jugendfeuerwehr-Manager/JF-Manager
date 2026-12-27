import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { memberCardFieldsApi } from '@/api/memberCardFields'
import type { MemberCardFieldsOverview, MemberCardFieldsTarget } from '@/types/memberTable'
import { getApiErrorMessage } from '@/utils/apiError'
import { cachedLoader } from '@/utils/responseCache'

/** Same as on the server; applies until the settings are loaded. */
const DEFAULT_FIELDS = ['age', 'group']

export const useMemberCardFieldsStore = defineStore('memberCardFields', () => {
  const overview = ref<MemberCardFieldsOverview | null>(null)
  const saving = ref(false)
  const error = ref<string | null>(null)

  const canEdit = computed(
    () => !!overview.value && (overview.value.organization.editable || overview.value.departments.some((row) => row.editable)),
  )

  const loadCardFields = cachedLoader({
    name: 'memberCardFields',
    request: () => memberCardFieldsApi.list(),
    apply: (data) => { overview.value = data },
    error,
    message: 'Einstellungen der Handykarten konnten nicht geladen werden',
  })

  async function fetchCardFields() {
    await loadCardFields().catch(() => undefined)
  }

  function rowOf(target: MemberCardFieldsTarget) {
    if (target === 'org') return overview.value?.organization
    return overview.value?.departments.find((row) => row.id === target)
  }

  /** Column keys on the cards of a department; without one ("Alle Abteilungen") the organisation's. */
  function fieldsFor(department: number | null): string[] {
    return (rowOf(department ?? 'org') ?? rowOf('org'))?.effective ?? DEFAULT_FIELDS
  }

  /** `fields` null: the department follows the organisation again. */
  async function save(target: MemberCardFieldsTarget, fields: string[] | null): Promise<boolean> {
    saving.value = true
    error.value = null
    try {
      await memberCardFieldsApi.update(target, { fields, version: rowOf(target)?.version ?? 0 })
      await fetchCardFields()
      return true
    } catch (e) {
      error.value = getApiErrorMessage(e, 'Einstellung konnte nicht gespeichert werden')
      return false
    } finally {
      saving.value = false
    }
  }

  return { overview, saving, error, canEdit, fetchCardFields, rowOf, fieldsFor, save }
})
