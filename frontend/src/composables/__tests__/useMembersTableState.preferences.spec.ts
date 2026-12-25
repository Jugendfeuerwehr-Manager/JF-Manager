import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useMembersTableState } from '../useMembersTableState'
import type { MemberColumn, MemberTableView } from '@/types/memberTable'

const { route, prefs, fetchMembers, replace, departments } = vi.hoisted(() => ({
  route: { query: {} as Record<string, string> },
  prefs: { load: vi.fn(), save: vi.fn() },
  fetchMembers: vi.fn(),
  replace: vi.fn(),
  departments: { activeDepartmentId: 7 },
}))

vi.mock('vue-router', () => ({ useRoute: () => route, useRouter: () => ({ replace }) }))
vi.mock('@/stores/members', () => ({ useMembersStore: () => ({ fetchMembers }) }))
vi.mock('@/stores/departments', () => ({ useDepartmentsStore: () => departments }))
vi.mock('@/stores/listPreferences', () => ({ useListPreferencesStore: () => prefs }))

const ids = (...values: string[]) => values.map((value) => ({ value, label: `Nr. ${value}` }))
const base = { group: 'Person' as const, icon: 'pi pi-user' }
const available: MemberColumn[] = [
  { ...base, key: 'age', label: 'Alter', sortField: 'age', filter: { kind: 'range', input: 'number' } },
  { ...base, key: 'group', label: 'Gruppen', filter: { kind: 'choice', options: ids('4') } },
  { ...base, key: 'status', label: 'Status', filter: { kind: 'choice', options: ids('2', '3') } },
  { ...base, key: 'city', label: 'Ort', filter: { kind: 'text' } },
  { ...base, key: 'qualification.9', label: 'Funk', include: 'qualifications', filter: { kind: 'qualification' } },
]
const view = (key: string, data: Partial<MemberTableView['data']>): MemberTableView => ({
  key, name: key, builtIn: true, shared: false, icon: '', data: { columns: [], filters: {}, sortField: 'lastname', sortOrder: 1, ...data },
})
const views = [
  view('standard', { columns: ['age', 'group', 'status'] }),
  view('5', { columns: ['qualification.9', 'gone'], filters: { 'qualification.9': 'missing', status: '99' }, sortField: 'age', sortOrder: -1 }),
]
const create = () => useMembersTableState(() => available, () => views)

describe('useMembersTableState', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    vi.clearAllMocks()
    fetchMembers.mockResolvedValue(undefined)
    prefs.load.mockResolvedValue({})
    route.query = {}
    departments.activeDepartmentId = 7
  })
  afterEach(() => vi.useRealTimers())

  it('applies the saved settings of the active department', async () => {
    prefs.load.mockResolvedValue({ columns: ['status', 'age'], filters: { 'age.min': '10' }, rows: 50, sortField: 'age', sortOrder: -1 })
    const state = create()
    await state.restore()
    expect(prefs.load).toHaveBeenCalledWith('members', 7)
    expect(state.columnKeys.value).toEqual(['status', 'age'])
    expect(state.filters.value).toEqual({ 'age.min': '10' })
    expect(state.lazyParams.rows).toBe(50)
    expect(state.listParams().ordering).toBe('-age')
    expect(state.viewChanged.value).toBe(true)
  })

  it('takes over filters saved before columns could be chosen', async () => {
    prefs.load.mockResolvedValue({ status: 2, group: 4, sortField: 'lastname', sortOrder: 1 })
    const state = create()
    await state.restore()
    expect(state.filters.value).toEqual({ status: '2', group: '4' })
    expect(state.columnKeys.value).toEqual(['age', 'group', 'status'])
  })

  it('keeps the settings of a shared link instead of the saved ones', async () => {
    route.query = { status: '3', columns: 'status,qualification.9', search: 'Mia' }
    const state = create()
    await state.restore()
    expect(prefs.load).not.toHaveBeenCalled()
    expect(state.filters.value).toEqual({ status: '3' })
    expect(state.columnKeys.value).toEqual(['status', 'qualification.9'])
  })

  it('ignores the link of the previous department after switching', async () => {
    await create().restore()
    route.query = { status: '3' }
    departments.activeDepartmentId = 8
    const state = create()
    await state.restore()
    expect(prefs.load).toHaveBeenLastCalledWith('members', 8)
    expect(state.filters.value).toEqual({})
  })

  it('offers the combined qualification filter next to a single qualification', async () => {
    const all: MemberColumn = { ...base, key: 'qualifications', label: 'Alle', include: 'qualifications', filter: { kind: 'qualifications', options: ids('9') } }
    const state = useMembersTableState(() => [...available, all], () => views)
    await state.restore()
    expect(state.filterColumns.value.map((column) => column.key)).not.toContain('qualifications')
    state.addColumns(['qualification.9', 'age'])
    expect(state.columnKeys.value).toEqual(['age', 'group', 'status', 'qualification.9'])
    expect(state.filterColumns.value.map((column) => column.key)).toContain('qualifications')
  })

  it('tells when a view has filters this account cannot use', async () => {
    const state = create()
    await state.restore()
    expect(state.applyView('standard')).toBe(true)
    expect(state.applyView('5')).toBe(false)
  })

  it('requests the optional fields the phone cards need', async () => {
    const state = useMembersTableState(() => available, () => views, () => [available[4]!])
    await state.restore()
    await state.loadData()
    expect(fetchMembers).toHaveBeenLastCalledWith(expect.objectContaining({ include: 'qualifications' }))
  })

  it('never saves search texts', async () => {
    const state = create()
    await state.restore()
    state.setSearch('Mia Beispiel')
    state.setFilters({ group: '4', city: 'Musterstadt' })
    vi.advanceTimersByTime(2000)
    expect(prefs.save).toHaveBeenCalledTimes(1)
    const [, department, data] = prefs.save.mock.calls[0]!
    expect(department).toBe(7)
    expect(data).toMatchObject({ filters: { group: '4' }, rows: 20, activeView: 'standard' })
    expect(JSON.stringify(data)).not.toMatch(/Mia|Musterstadt/)
    expect(fetchMembers).toHaveBeenLastCalledWith(expect.objectContaining({ search: 'Mia Beispiel', city: 'Musterstadt', group: '4' }))
  })

  it('applies a view without what no longer exists and requests the data it needs', async () => {
    const state = create()
    await state.restore()
    state.applyView('5')
    expect(state.columnKeys.value).toEqual(['qualification.9'])
    expect(state.filters.value).toEqual({ 'qualification.9': 'missing' })
    expect(state.viewChanged.value).toBe(false)
    expect(fetchMembers).toHaveBeenLastCalledWith(expect.objectContaining({ include: 'qualifications', ordering: '-age' }))
  })

  it('offers the filters of the shown columns and keeps hidden ones that still apply', async () => {
    const state = create()
    await state.restore()
    expect(state.filterColumns.value.map((entry) => entry.key)).toEqual(['age', 'group', 'status'])
    state.setFilters({ status: '2' })
    state.setColumns(['age'])
    expect(state.filterColumns.value.map((entry) => entry.key)).toEqual(['age', 'status'])
  })

  it('returns to the name order when the sorted column is hidden', async () => {
    const state = create()
    await state.restore()
    state.setSort('age', -1)
    state.setColumns(['status'])
    expect(state.listParams().ordering).toBe('lastname')
  })

  it('loads again only when a new column needs more data', async () => {
    const state = create()
    await state.restore()
    state.setColumns(['status', 'age'])
    expect(fetchMembers).not.toHaveBeenCalled()
    state.setColumns(['status', 'age', 'qualification.9'])
    expect(fetchMembers).toHaveBeenCalledTimes(1)
  })
})
