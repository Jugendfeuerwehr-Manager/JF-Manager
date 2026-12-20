import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import type { AxiosResponse, InternalAxiosRequestConfig } from 'axios'
import { useGroupPoliciesStore } from '../groupPolicies'
import { groupPoliciesApi } from '@/api/members'
import type { GroupPolicyOverview } from '@/types/groupPolicies'

vi.mock('@/api/members')

function ok<T>(data: T): AxiosResponse<T> {
  return { data, status: 200, statusText: 'OK', headers: {}, config: { headers: {} } as InternalAxiosRequestConfig }
}

function overview(): GroupPolicyOverview {
  return {
    organization: { value: false, effective: false, editable: true, version: 2, members_in_several_groups: 0 },
    departments: [
      { id: 7, name: 'Musterstadt-Nord', code: 'nord', color: '#2563eb', value: true, effective: true, editable: true, version: 5, members_in_several_groups: 1 },
    ],
  }
}

describe('groupPolicies store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    vi.mocked(groupPoliciesApi.list).mockResolvedValue(ok(overview()))
    vi.mocked(groupPoliciesApi.update).mockResolvedValue(ok(undefined))
  })

  it('saves the organisation first, each row with the version it read', async () => {
    const store = useGroupPoliciesStore()
    await store.fetchPolicies()

    const done = await store.saveChanges([{ target: 7, value: null }, { target: 'org', value: true }])

    expect(done).toBe(true)
    expect(vi.mocked(groupPoliciesApi.update).mock.calls).toEqual([
      ['org', { allow_multiple_groups: true, version: 2 }],
      [7, { allow_multiple_groups: null, version: 5 }],
    ])
  })

  it('reports the members that block "one group" and keeps the conflict after reloading', async () => {
    vi.mocked(groupPoliciesApi.update).mockRejectedValue({
      response: {
        status: 409,
        data: { code: 'multiple_groups_in_use', detail: 'x', count: 2, members: [{ id: 3, full_name: 'Mia Becker', groups: ['A', 'B'] }], hidden_count: 1 },
      },
    })
    const store = useGroupPoliciesStore()
    await store.fetchPolicies()

    const done = await store.saveChanges([{ target: 7, value: false }])

    expect(done).toBe(false)
    expect(store.conflict).toMatchObject({ target: 7, label: 'Musterstadt-Nord', count: 2, hidden_count: 1 })
    expect(store.error).toBeNull()
    expect(groupPoliciesApi.list).toHaveBeenCalledTimes(2)
  })

  it('shows the server message for a stale version', async () => {
    vi.mocked(groupPoliciesApi.update).mockRejectedValue({
      response: { status: 409, data: { code: 'stale', detail: 'Die Einstellung wurde inzwischen geändert. Bitte neu laden.' } },
    })
    const store = useGroupPoliciesStore()
    await store.fetchPolicies()

    await store.saveChanges([{ target: 'org', value: true }])

    expect(store.conflict).toBeNull()
    expect(store.error).toBe('Die Einstellung wurde inzwischen geändert. Bitte neu laden.')
  })
})
