import { defineStore } from 'pinia'
import { ref } from 'vue'
import { departmentRolesApi, departmentsApi } from '@/api/departments'
import type { DepartmentCreate, UserDepartmentRole } from '@/types/departments'
import { useDepartmentsStore } from '@/stores/departments'
import { collectAllPages } from '@/utils/allPages'
import { getApiErrorMessage } from '@/utils/apiError'

/** Start values of a new department. */
export const EMPTY_DEPARTMENT = { name: '', code: '', color: '#2563EB', description: '', address: '', phone: '', is_active: true }

/** Editing departments and who belongs to them (administration). */
export const useDepartmentTeamsStore = defineStore('departmentTeams', () => {
  const departmentId = ref<number | null>(null)
  const members = ref<UserDepartmentRole[]>([])
  const loading = ref(false)
  const saving = ref(false)
  const error = ref<string | null>(null)

  async function loadTeam(id: number) {
    if (departmentId.value !== id) members.value = []
    departmentId.value = id
    loading.value = true
    error.value = null
    try {
      const { results } = await collectAllPages((params: { limit?: number; offset?: number }) => departmentRolesApi.list({ ...params, department: id }))
      if (departmentId.value === id) members.value = results
    } catch (e) {
      if (departmentId.value === id) error.value = getApiErrorMessage(e, 'Das Team konnte nicht geladen werden.')
    } finally {
      if (departmentId.value === id) loading.value = false
    }
  }

  async function change(action: () => Promise<unknown>, message: string): Promise<boolean> {
    saving.value = true
    error.value = null
    try {
      await action()
      return true
    } catch (e) {
      error.value = getApiErrorMessage(e, message)
      return false
    } finally {
      saving.value = false
    }
  }

  /** Belonging to a department is possible without a role; the role follows in a second step. */
  async function addMember(userId: number): Promise<boolean> {
    const id = departmentId.value
    if (id === null) return false
    const ok = await change(() => departmentRolesApi.create({ user: userId, department: id, group_ids: [] }), 'Die Person konnte nicht hinzugefügt werden.')
    if (ok) await loadTeam(id)
    return ok
  }

  /** Also takes the roles given in this department; roles from LDAP or single sign-on stay. */
  async function removeMember(membershipId: number): Promise<boolean> {
    const id = departmentId.value
    if (id === null) return false
    const ok = await change(() => departmentRolesApi.delete(membershipId), 'Die Person konnte nicht entfernt werden.')
    if (ok) await loadTeam(id)
    return ok
  }

  /** Returns the id of the saved department, or null. */
  async function saveDepartment(id: number | null, data: DepartmentCreate): Promise<number | null> {
    let savedId: number | null = null
    const ok = await change(async () => {
      const response = id === null ? await departmentsApi.create(data) : await departmentsApi.update(id, data)
      savedId = response.data.id
    }, 'Die Abteilung konnte nicht gespeichert werden.')
    if (!ok) return null
    await useDepartmentsStore().fetchDepartments()
    return savedId
  }

  async function removeDepartment(id: number): Promise<boolean> {
    const ok = await change(() => departmentsApi.delete(id), 'Die Abteilung konnte nicht gelöscht werden.')
    if (ok) await useDepartmentsStore().fetchDepartments()
    return ok
  }

  return { departmentId, members, loading, saving, error, loadTeam, addMember, removeMember, saveDepartment, removeDepartment }
})
