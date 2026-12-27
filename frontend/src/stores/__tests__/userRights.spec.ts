import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { useUserRightsStore } from '../userRights'

const api = vi.hoisted(() => ({
  options: vi.fn(),
  explain: vi.fn(),
  preview: vi.fn(),
  apply: vi.fn(),
  individual: vi.fn(),
  setIndividual: vi.fn(),
}))
vi.mock('@/api/role-assignments', () => ({ roleAssignmentsApi: api }))

const options = {
  people: [{ id: 7, name: 'Lea Hoffmann' }],
  departments: [{ id: 1, name: 'Nord' }, { id: 2, name: 'Mitte' }],
  organization_allowed: true,
  individual_allowed: true,
  roles: [
    { id: 10, name: 'Betreuer', description: '', scope: 'department', department_ids: [1, 2], permissions: ['members.view_member'] },
    { id: 11, name: 'Jugendwart', description: '', scope: 'organization', department_ids: [null], permissions: [] },
  ],
}
const betreuerNord = {
  kind: 'role', role: 'Betreuer', template_id: 10, department_id: 1, department: 'Nord',
  sources: [{ source: 'local', source_key: '' }], permissions: ['members.view_member'],
}

describe('user rights store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    Object.values(api).forEach(mock => mock.mockReset())
    api.options.mockResolvedValue({ data: options })
    api.explain.mockResolvedValue({ data: { roles: [betreuerNord] } })
    api.individual.mockResolvedValue({ data: { organization: [], departments: {} } })
    api.preview.mockResolvedValue({ data: { fingerprint: 'fp' } })
    api.apply.mockResolvedValue({ data: { saved: true, roles: [] } })
  })

  it('shows columns for the organisation and every assignable department', async () => {
    const store = useUserRightsStore()
    await store.load(7)
    expect(store.columns.map(column => column.name)).toEqual(['Ganze Organisation', 'Nord', 'Mitte'])
    expect(store.cell(10, 1)).toMatchObject({ assigned: true, wanted: true, editable: true })
    expect(store.cell(10, 2)).toMatchObject({ assigned: false, wanted: false })
  })

  it('collects toggles and saves each one as reviewed add or remove', async () => {
    const store = useUserRightsStore()
    await store.load(7)
    store.toggle(10, 1)
    store.toggle(10, 2)
    expect(store.cell(10, 1)).toMatchObject({ wanted: false, changed: true })
    expect(await store.saveRoles()).toBe(2)
    expect(api.preview).toHaveBeenCalledWith({ user_id: 7, department_id: 1, template_id: 10, operation: 'remove' })
    expect(api.apply).toHaveBeenCalledWith({ user_id: 7, department_id: 2, template_id: 10, operation: 'add', fingerprint: 'fp' })
    expect(store.pending).toEqual([])
  })

  it('previews the roles as they will be after saving', async () => {
    const store = useUserRightsStore()
    await store.load(7)
    store.toggle(10, 1)
    store.toggle(10, 2)
    expect(store.previewRoles.map(row => [row.role, row.department_id])).toEqual([['Betreuer', 2]])
    store.discard()
    expect(store.previewRoles).toEqual([expect.objectContaining({ role: 'Betreuer', department_id: 1 })])
  })

  it('keeps the failed change pending and reports the error', async () => {
    const store = useUserRightsStore()
    await store.load(7)
    store.toggle(10, 2)
    api.apply.mockRejectedValueOnce(new Error('conflict'))
    expect(await store.saveRoles()).toBe(0)
    expect(store.pending).toEqual(['10:2'])
    expect(store.error).toBeTruthy()
  })

  it('does not toggle roles granted only by LDAP or OIDC', async () => {
    api.explain.mockResolvedValue({ data: { roles: [{ ...betreuerNord, sources: [{ source: 'ldap', source_key: '3' }] }] } })
    const store = useUserRightsStore()
    await store.load(7)
    store.toggle(10, 1)
    expect(store.cell(10, 1)).toMatchObject({ externalOnly: true, editable: false, changed: false })
  })

  it('saves individual rights for one area', async () => {
    api.setIndividual.mockResolvedValue({ data: { organization: [], departments: { 1: ['members.view_member'] } } })
    const store = useUserRightsStore()
    await store.load(7)
    expect(await store.saveIndividual(1, ['members.view_member'])).toBe(true)
    expect(api.setIndividual).toHaveBeenCalledWith({ user_id: 7, department_id: 1, permissions: ['members.view_member'] })
    expect(store.individual?.departments['1']).toEqual(['members.view_member'])
  })
})
