import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { roleTemplatesApi } from '@/api/role-templates'
import { getApiErrorMessage } from '@/utils/apiError'
import type { RoleTemplate, RoleTemplateComparison } from '@/types/role-templates'

export type TemplateScope = 'department' | 'organization'

export interface TemplateDraft {
  name: string
  description: string
  scope: TemplateScope
  is_delegable: boolean
  permissions: string[]
}

const ORGANIZATION_SCOPE = 'departments.can_access_all_departments'

function draftFrom(comparison: RoleTemplateComparison): TemplateDraft {
  return {
    name: comparison.name,
    description: comparison.description,
    scope: comparison.scope === 'organization' ? 'organization' : 'department',
    is_delegable: comparison.is_delegable,
    permissions: [...comparison.actual_permissions].sort(),
  }
}

/** Role templates with one editable draft: name, description and rights. */
export const useRoleTemplatesStore = defineStore('roleTemplates', () => {
  const templates = ref<RoleTemplate[]>([])
  const selectedId = ref<number | null>(null)
  const comparison = ref<RoleTemplateComparison | null>(null)
  const draft = ref<TemplateDraft | null>(null)
  const creating = ref(false)
  const loading = ref(false)
  const saving = ref(false)
  const error = ref<string | null>(null)

  const saved = computed<TemplateDraft | null>(() => {
    if (creating.value) return { name: '', description: '', scope: draft.value?.scope ?? 'department', is_delegable: false, permissions: [] }
    return comparison.value ? draftFrom(comparison.value) : null
  })

  const dirty = computed(() => {
    if (!draft.value || !saved.value) return false
    return JSON.stringify({ ...draft.value, permissions: [...draft.value.permissions].sort() }) !== JSON.stringify(saved.value)
  })

  async function load() {
    loading.value = true
    error.value = null
    try {
      const rows: RoleTemplate[] = []
      let offset = 0
      while (true) {
        const data = (await roleTemplatesApi.list(offset)).data
        const page = Array.isArray(data) ? data : data.results
        rows.push(...page)
        if (Array.isArray(data) || !data.next || page.length === 0) break
        offset += page.length
      }
      templates.value = rows.sort((a, b) => a.name.localeCompare(b.name, 'de'))
    } catch (e) {
      error.value = getApiErrorMessage(e, 'Rollen konnten nicht geladen werden.')
    } finally {
      loading.value = false
    }
  }

  async function select(id: number) {
    creating.value = false
    if (selectedId.value !== id) {
      comparison.value = null
      draft.value = null
    }
    selectedId.value = id
    error.value = null
    try {
      const loaded = (await roleTemplatesApi.compare(id)).data
      // Another role may have been opened in the meantime.
      if (selectedId.value !== id) return
      comparison.value = loaded
      draft.value = draftFrom(loaded)
    } catch (e) {
      if (selectedId.value === id) error.value = getApiErrorMessage(e, 'Die Rolle konnte nicht geladen werden.')
    }
  }

  function startNew() {
    creating.value = true
    selectedId.value = null
    comparison.value = null
    draft.value = { name: '', description: '', scope: 'department', is_delegable: false, permissions: [] }
  }

  /** Nothing chosen: only the list is shown. */
  function close() {
    creating.value = false
    selectedId.value = null
    comparison.value = null
    draft.value = null
    error.value = null
  }

  function updateDraft(patch: Partial<TemplateDraft>) {
    if (!draft.value) return
    if (patch.scope && !creating.value) return
    draft.value = { ...draft.value, ...patch }
  }

  function discard() {
    if (creating.value) {
      startNew()
      return
    }
    if (comparison.value) draft.value = draftFrom(comparison.value)
  }

  /** Put back the rights of the built-in standard version. */
  function resetToStandard() {
    if (!draft.value || !comparison.value?.expected_permissions) return
    draft.value = { ...draft.value, permissions: [...comparison.value.expected_permissions].sort() }
  }

  function withScope(permissions: string[], scope: TemplateScope) {
    const rest = permissions.filter(name => name !== ORGANIZATION_SCOPE)
    return scope === 'organization' ? [...rest, ORGANIZATION_SCOPE].sort() : rest.sort()
  }

  async function save(): Promise<boolean> {
    if (!draft.value || saving.value) return false
    saving.value = true
    error.value = null
    try {
      if (creating.value) {
        const created = (await roleTemplatesApi.create({
          name: draft.value.name.trim(),
          description: draft.value.description,
          scope: draft.value.scope,
          is_delegable: draft.value.scope === 'department' && draft.value.is_delegable,
          permissions: withScope(draft.value.permissions, draft.value.scope),
        })).data
        creating.value = false
        await load()
        await select(created.id)
        return true
      }
      if (!comparison.value || selectedId.value === null) return false
      const id = selectedId.value
      const before = draftFrom(comparison.value)
      const meta: { name?: string; description?: string; is_delegable?: boolean } = {}
      if (draft.value.name !== before.name) meta.name = draft.value.name.trim()
      if (draft.value.description !== before.description) meta.description = draft.value.description
      if (draft.value.is_delegable !== before.is_delegable) meta.is_delegable = draft.value.is_delegable
      if (Object.keys(meta).length) {
        await roleTemplatesApi.update(id, { fingerprint: comparison.value.fingerprint, ...meta })
        comparison.value = (await roleTemplatesApi.compare(id)).data
      }
      const permissions = withScope(draft.value.permissions, before.scope)
      if (JSON.stringify(permissions) !== JSON.stringify([...comparison.value.actual_permissions].sort())) {
        comparison.value = (await roleTemplatesApi.applyPermissions(id, { fingerprint: comparison.value.fingerprint, permissions })).data
      }
      await load()
      await select(id)
      return true
    } catch (e) {
      error.value = getApiErrorMessage(e, 'Die Rolle konnte nicht gespeichert werden.')
      return false
    } finally {
      saving.value = false
    }
  }

  async function copy(): Promise<boolean> {
    if (!comparison.value || selectedId.value === null || saving.value) return false
    saving.value = true
    error.value = null
    try {
      const copy = (await roleTemplatesApi.duplicate(selectedId.value, {
        fingerprint: comparison.value.fingerprint,
        name: `${comparison.value.name} (Kopie)`,
        description: comparison.value.description,
      })).data
      await load()
      await select(copy.id)
      return true
    } catch (e) {
      error.value = getApiErrorMessage(e, 'Die Rolle konnte nicht kopiert werden.')
      return false
    } finally {
      saving.value = false
    }
  }

  async function archive(): Promise<boolean> {
    if (!comparison.value || selectedId.value === null || saving.value) return false
    saving.value = true
    error.value = null
    try {
      await roleTemplatesApi.archive(selectedId.value, comparison.value.fingerprint)
      await load()
      await select(selectedId.value)
      return true
    } catch (e) {
      error.value = getApiErrorMessage(e, 'Die Rolle konnte nicht archiviert werden.')
      return false
    } finally {
      saving.value = false
    }
  }

  async function setDelegation(approved: boolean): Promise<boolean> {
    if (!comparison.value || selectedId.value === null || saving.value) return false
    saving.value = true
    error.value = null
    try {
      await roleTemplatesApi.delegation(selectedId.value, comparison.value.fingerprint, approved)
      await select(selectedId.value)
      return true
    } catch (e) {
      error.value = getApiErrorMessage(e, 'Die Freigabe konnte nicht geändert werden.')
      return false
    } finally {
      saving.value = false
    }
  }

  return {
    templates, selectedId, comparison, draft, saved, creating, loading, saving, error, dirty,
    load, select, startNew, close, updateDraft, discard, resetToStandard, save, copy, archive, setDelegation,
  }
})
