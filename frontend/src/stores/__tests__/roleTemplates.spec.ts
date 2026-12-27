import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { useRoleTemplatesStore } from '../roleTemplates'

const api = vi.hoisted(() => ({
  list: vi.fn(),
  compare: vi.fn(),
  update: vi.fn(),
  applyPermissions: vi.fn(),
  create: vi.fn(),
  duplicate: vi.fn(),
  archive: vi.fn(),
  delegation: vi.fn(),
  permissions: vi.fn(),
}))
vi.mock('@/api/role-templates', () => ({ roleTemplatesApi: api }))

const template = {
  id: 3, key: 'youth_director', name: 'Jugendwart', description: 'Leitung', template_version: 1,
  scope: 'organization', is_delegable: false, is_archived: false, group: { id: 9, name: 'g' }, is_standard: true,
}
const comparison = {
  ...template,
  actual_permissions: ['departments.can_access_all_departments', 'members.view_member'],
  expected_permissions: ['departments.can_access_all_departments', 'members.change_member', 'members.view_member'],
  expected_metadata: null, metadata_differences: null, missing_permissions: [], extra_permissions: [],
  assignment_counts: { global_users: 2, staff_users: 0, department_roles: 1, ldap_mappings: 0, oidc_mappings: 0 },
  fingerprint: 'fp-1',
}

describe('role templates store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    Object.values(api).forEach(mock => mock.mockReset())
    api.list.mockResolvedValue({ data: { count: 1, next: null, results: [template] } })
    api.compare.mockResolvedValue({ data: comparison })
    api.update.mockResolvedValue({ data: template })
    api.applyPermissions.mockResolvedValue({ data: comparison })
  })

  it('opens a template as draft only when it is chosen', async () => {
    const store = useRoleTemplatesStore()
    await store.load()
    expect(store.draft).toBeNull()
    await store.select(3)
    expect(store.draft).toMatchObject({ name: 'Jugendwart', scope: 'organization' })
    expect(store.dirty).toBe(false)
  })

  it('saves name and rights with fresh fingerprints and keeps the organisation scope', async () => {
    const store = useRoleTemplatesStore()
    await store.load()
    await store.select(3)
    store.updateDraft({ name: 'Jugendwartin', permissions: ['members.view_member', 'members.export_member'] })
    expect(store.dirty).toBe(true)
    expect(await store.save()).toBe(true)
    expect(api.update).toHaveBeenCalledWith(3, { fingerprint: 'fp-1', name: 'Jugendwartin' })
    expect(api.applyPermissions).toHaveBeenCalledWith(3, {
      fingerprint: 'fp-1',
      permissions: ['departments.can_access_all_departments', 'members.export_member', 'members.view_member'],
    })
  })

  it('resets rights to the standard version and cannot change the scope of a saved template', async () => {
    const store = useRoleTemplatesStore()
    await store.load()
    await store.select(3)
    store.resetToStandard()
    expect(store.draft?.permissions).toContain('members.change_member')
    store.updateDraft({ scope: 'department' })
    expect(store.draft?.scope).toBe('organization')
  })

  it('creates a new template with its rights', async () => {
    api.create.mockResolvedValue({ data: { ...template, id: 4 } })
    const store = useRoleTemplatesStore()
    await store.load()
    store.startNew()
    expect(store.dirty).toBe(false)
    store.updateDraft({ name: 'Zeltlager', permissions: ['members.view_member'] })
    expect(await store.save()).toBe(true)
    expect(api.create).toHaveBeenCalledWith({
      name: 'Zeltlager', description: '', scope: 'department', is_delegable: false, permissions: ['members.view_member'],
    })
  })
})
