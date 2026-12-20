/**
 * Group policy per department (issue #76): may a member belong to several groups?
 */

import { defineStore } from 'pinia'
import { ref } from 'vue'
import { groupPoliciesApi } from '@/api/members'
import { getApiErrorMessage } from '@/utils/apiError'
import type { GroupPolicyConflict, GroupPolicyOverview, GroupPolicyTarget } from '@/types/groupPolicies'

export interface GroupPolicyChange {
  target: GroupPolicyTarget
  value: boolean | null
}

/** A refused "one group": which row, and the members that block it. */
export interface GroupPolicyConflictState extends GroupPolicyConflict {
  target: GroupPolicyTarget
  label: string
}

function conflictOf(error: unknown): GroupPolicyConflict | null {
  const response = (error as { response?: { status?: number, data?: unknown } }).response
  if (response?.status !== 409) return null
  const data = response.data as Partial<GroupPolicyConflict> | undefined
  if (data?.code !== 'multiple_groups_in_use') return null
  return data as GroupPolicyConflict
}

export const useGroupPoliciesStore = defineStore('groupPolicies', () => {
  const overview = ref<GroupPolicyOverview | null>(null)
  const loading = ref(false)
  const saving = ref(false)
  const error = ref<string | null>(null)
  const conflict = ref<GroupPolicyConflictState | null>(null)

  async function fetchPolicies() {
    loading.value = true
    error.value = null
    try {
      overview.value = (await groupPoliciesApi.list()).data
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Gruppen-Einstellungen konnten nicht geladen werden')
    } finally {
      loading.value = false
    }
  }

  /** Fresh rows and versions after saving; keeps the save error, if any. */
  async function reload() {
    try {
      overview.value = (await groupPoliciesApi.list()).data
    } catch {
      // The save result is what matters here; the next fetch reports a lasting problem.
    }
  }

  function versionOf(target: GroupPolicyTarget): number {
    if (!overview.value) return 0
    if (target === 'org') return overview.value.organization.version
    return overview.value.departments.find((row) => row.id === target)?.version ?? 0
  }

  function labelOf(target: GroupPolicyTarget): string {
    if (target === 'org') return 'Die Organisation'
    return overview.value?.departments.find((row) => row.id === target)?.name ?? 'Die Abteilung'
  }

  /**
   * Saves the changed rows one after another, the organisation first. Stops at the first refusal,
   * reloads and reports it; rows saved before stay saved. Returns whether everything was saved.
   */
  async function saveChanges(changes: GroupPolicyChange[]): Promise<boolean> {
    saving.value = true
    error.value = null
    conflict.value = null
    const ordered = [...changes].sort((a, b) => Number(b.target === 'org') - Number(a.target === 'org'))
    let current: GroupPolicyTarget = 'org'
    try {
      for (const change of ordered) {
        current = change.target
        await groupPoliciesApi.update(change.target, {
          allow_multiple_groups: change.value,
          version: versionOf(change.target),
        })
      }
      return true
    } catch (err) {
      const refused = conflictOf(err)
      if (refused) {
        conflict.value = { ...refused, target: current, label: labelOf(current) }
      } else {
        error.value = getApiErrorMessage(err, 'Gruppen-Einstellungen konnten nicht gespeichert werden')
      }
      return false
    } finally {
      await reload()
      saving.value = false
    }
  }

  function clearConflict() {
    conflict.value = null
  }

  return { overview, loading, saving, error, conflict, fetchPolicies, saveChanges, clearConflict }
})
