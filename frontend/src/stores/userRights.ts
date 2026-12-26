import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { roleAssignmentsApi } from '@/api/role-assignments'
import { getApiErrorMessage } from '@/utils/apiError'
import { ORGANIZATION, roleCellKey } from '@/utils/permissionMatrix'
import type { IndividualPermissions, RoleAssignmentOptions, RoleExplanation } from '@/types/role-assignments'

export interface RoleCell {
  templateId: number
  departmentId: number | null
  /** Saved state: the role applies here (from any source). */
  assigned: boolean
  /** Only LDAP/OIDC grant it; it cannot be removed here. */
  externalOnly: boolean
  /** The actor may switch this cell. */
  editable: boolean
  /** State after saving the pending changes. */
  wanted: boolean
  changed: boolean
}

export interface RightsColumn {
  key: string
  departmentId: number | null
  name: string
}

/** Roles and individual rights of one person, with pending role changes. */
export const useUserRightsStore = defineStore('userRights', () => {
  const userId = ref<number | null>(null)
  const options = ref<RoleAssignmentOptions | null>(null)
  const roles = ref<RoleExplanation[]>([])
  const individual = ref<IndividualPermissions | null>(null)
  const pending = ref<string[]>([])
  const loading = ref(false)
  const saving = ref(false)
  const error = ref<string | null>(null)
  let generation = 0

  const assigned = computed(() => {
    const cells = new Map<string, { local: boolean; external: boolean }>()
    for (const row of roles.value) {
      if (!row.template_id || row.kind === 'individual') continue
      const key = roleCellKey(row.template_id, row.department_id)
      const entry = cells.get(key) ?? { local: false, external: false }
      for (const source of row.sources) {
        if (source.source === 'local') entry.local = true
        else entry.external = true
      }
      cells.set(key, entry)
    }
    return cells
  })

  const columns = computed<RightsColumn[]>(() => {
    const columns: RightsColumn[] = []
    const seen = new Set<string>()
    const add = (departmentId: number | null, name: string) => {
      const key = String(departmentId ?? ORGANIZATION)
      if (seen.has(key)) return
      seen.add(key)
      columns.push({ key, departmentId, name })
    }
    if (options.value?.organization_allowed || roles.value.some(row => row.department_id === null && row.kind === 'role')) {
      add(null, 'Ganze Organisation')
    }
    for (const department of options.value?.departments ?? []) add(department.id, department.name)
    for (const row of roles.value) if (row.department_id !== null) add(row.department_id, row.department)
    return columns
  })

  function cell(templateId: number, departmentId: number | null): RoleCell {
    const key = roleCellKey(templateId, departmentId)
    const saved = assigned.value.get(key)
    const choice = options.value?.roles.find(role => role.id === templateId)
    const editable = Boolean(choice?.department_ids.includes(departmentId)) && !(saved && !saved.local && saved.external)
    const isAssigned = Boolean(saved)
    const changed = pending.value.includes(key)
    return {
      templateId,
      departmentId,
      assigned: isAssigned,
      externalOnly: Boolean(saved && !saved.local),
      editable,
      wanted: changed ? !isAssigned : isAssigned,
      changed,
    }
  }

  function toggle(templateId: number, departmentId: number | null) {
    const current = cell(templateId, departmentId)
    if (!current.editable || saving.value) return
    const key = roleCellKey(templateId, departmentId)
    pending.value = current.changed ? pending.value.filter(entry => entry !== key) : [...pending.value, key]
  }

  /** The roles after saving: what is granted now, plus and minus the pending changes. */
  const previewRoles = computed<RoleExplanation[]>(() => {
    const rows = [...roles.value]
    for (const key of pending.value) {
      const [template, area] = key.split(':')
      const templateId = Number(template)
      const departmentId = area === ORGANIZATION ? null : Number(area)
      if (cell(templateId, departmentId).assigned) {
        const index = rows.findIndex(row => row.kind !== 'individual' && row.template_id === templateId && row.department_id === departmentId)
        if (index >= 0) rows.splice(index, 1)
        continue
      }
      const role = options.value?.roles.find(entry => entry.id === templateId)
      rows.push({
        kind: 'role',
        role: role?.name ?? 'Rolle',
        template_id: templateId,
        department_id: departmentId,
        department: '',
        sources: [{ source: 'local', source_key: '' }],
        permissions: role?.permissions ?? [],
      })
    }
    return rows
  })

  /** Who and what this account may assign; the list of people for delegates comes from here. */
  async function loadOptions() {
    try {
      options.value = (await roleAssignmentsApi.options()).data
    } catch {
      // Without the right to assign roles there are no options; the own rights still load.
      options.value = null
    }
  }

  function discard() {
    pending.value = []
  }

  async function load(id: number) {
    const current = ++generation
    userId.value = id
    pending.value = []
    error.value = null
    loading.value = true
    try {
      const [choices, explanation] = await Promise.all([
        roleAssignmentsApi.options().catch(() => null),
        roleAssignmentsApi.explain(id),
      ])
      if (current !== generation) return
      options.value = choices?.data ?? null
      roles.value = explanation.data.roles
      individual.value = options.value?.individual_allowed ? (await roleAssignmentsApi.individual(id)).data : null
    } catch (e) {
      if (current === generation) error.value = getApiErrorMessage(e, 'Rollen und Rechte konnten nicht geladen werden.')
    } finally {
      if (current === generation) loading.value = false
    }
  }

  async function refreshRoles() {
    if (!userId.value) return
    roles.value = (await roleAssignmentsApi.explain(userId.value)).data.roles
  }

  /** Save every pending role change: review each one on the server, then apply it. */
  async function saveRoles(): Promise<number> {
    if (!userId.value || !pending.value.length || saving.value) return 0
    const current = generation
    saving.value = true
    error.value = null
    let saved = 0
    try {
      for (const key of [...pending.value]) {
        const [template, area] = key.split(':')
        const templateId = Number(template)
        const departmentId = area === ORGANIZATION ? null : Number(area)
        const input = {
          user_id: userId.value,
          department_id: departmentId,
          template_id: templateId,
          operation: cell(templateId, departmentId).assigned ? 'remove' as const : 'add' as const,
        }
        const preview = (await roleAssignmentsApi.preview(input)).data
        await roleAssignmentsApi.apply({ ...input, fingerprint: preview.fingerprint })
        pending.value = pending.value.filter(entry => entry !== key)
        saved += 1
      }
    } catch (e) {
      if (current === generation) error.value = getApiErrorMessage(e, 'Nicht alle Rollen konnten gespeichert werden.')
    } finally {
      if (current === generation) {
        await refreshRoles().catch(() => undefined)
        saving.value = false
      }
    }
    return saved
  }

  async function saveIndividual(departmentId: number | null, permissions: string[]): Promise<boolean> {
    if (!userId.value || saving.value) return false
    const current = generation
    saving.value = true
    error.value = null
    try {
      const response = await roleAssignmentsApi.setIndividual({ user_id: userId.value, department_id: departmentId, permissions })
      if (current !== generation) return false
      individual.value = response.data
      await refreshRoles()
      return true
    } catch (e) {
      if (current === generation) error.value = getApiErrorMessage(e, 'Einzelrechte konnten nicht gespeichert werden.')
      return false
    } finally {
      if (current === generation) saving.value = false
    }
  }

  function clear() {
    generation++
    userId.value = null
    options.value = null
    roles.value = []
    individual.value = null
    pending.value = []
    error.value = null
  }

  return {
    userId, options, roles, individual, pending, loading, saving, error,
    columns, previewRoles, cell, toggle, loadOptions, discard, load, saveRoles, saveIndividual, clear,
  }
})
