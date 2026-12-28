import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { flushPromises } from '@vue/test-utils'
import { clearResponseCache } from '@/utils/responseCache'
import { useMembersStore } from '../members'

const { membersApi } = vi.hoisted(() => ({ membersApi: { list: vi.fn() } }))
vi.mock('@/api/members', () => ({ membersApi, statusesApi: {}, groupsApi: {}, eventsApi: {}, eventTypesApi: {} }))

const row = (id: number, extra = {}) => ({ id, full_name: `Mitglied ${id}`, has_alert: false, ...extra })
const answer = (...results: object[]) => ({ data: { count: results.length, next: null, previous: null, results } })

describe('members known before their page opens', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    localStorage.clear()
    vi.clearAllMocks()
  })

  it('knows everybody after the background request and changes no list', async () => {
    membersApi.list.mockResolvedValue(answer(row(1), row(2, { street: 'Lindenweg 4' })))
    const store = useMembersStore()
    expect(store.knownMember(2)).toBeNull()
    store.preloadAllMembers()
    await flushPromises()
    expect(store.knownMember(2)).toMatchObject({ street: 'Lindenweg 4' })
    expect(store.members).toEqual([])
    store.preloadAllMembers()
    expect(membersApi.list).toHaveBeenCalledOnce()
  })

  it('never asks for notes, health or the card number of everybody', () => {
    membersApi.list.mockResolvedValue(answer())
    useMembersStore().preloadAllMembers()
    expect(membersApi.list.mock.calls[0]![0].include).toBe('canSwimm,qualifications,street,zip_code')
  })

  it('forgets them after a change and in another department', async () => {
    membersApi.list.mockResolvedValue(answer(row(1)))
    const store = useMembersStore()
    store.preloadAllMembers()
    await flushPromises()
    localStorage.setItem('activeDepartmentId', '2')
    expect(store.knownMember(1)).toBeNull()
    localStorage.clear()
    expect(store.knownMember(1)).not.toBeNull()
    clearResponseCache()
    expect(store.knownMember(1)).toBeNull()
  })

  it('takes rows of the open list, but not those a form replaced', () => {
    const store = useMembersStore()
    store.members = [row(1), { id: 2, full_name: 'Aus dem Formular' }] as never
    expect(store.knownMember(1)).not.toBeNull()
    expect(store.knownMember(2)).toBeNull()
  })

  it('leaves connections alone that save data', () => {
    vi.stubGlobal('navigator', { connection: { saveData: true } })
    useMembersStore().preloadAllMembers()
    expect(membersApi.list).not.toHaveBeenCalled()
    vi.unstubAllGlobals()
  })
})
