import { computed, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import { useQueryTableState } from '@/composables/useQueryTableState'
import { useMembersStore } from '@/stores/members'
import { useDepartmentsStore } from '@/stores/departments'
import { useListPreferencesStore } from '@/stores/listPreferences'
import type { MemberListParams } from '@/api/members'
import type { MemberLazyParams } from '@/types/members'
import type { MemberColumn, MemberTableFilters, MemberTableView, MemberViewData } from '@/types/memberTable'
import { NAME_COLUMN, filterKeys, pruneFilters, storableFilters } from '@/utils/memberColumns'

const DEFAULT_SORT = { sortField: 'lastname', sortOrder: 1 as 1 | -1 }
const URL_DEFAULTS = { offset: 0, rows: 20, ...DEFAULT_SORT, view: 'standard' }
// URL parameters that are no column filters.
const RESERVED = new Set(['search', 'offset', 'rows', 'sortField', 'sortOrder', 'columns', 'view', 'department'])

let filterDebounce: ReturnType<typeof setTimeout> | null = null
let saveDebounce: ReturnType<typeof setTimeout> | null = null
/** The page is rebuilt per department; the URL of the previous one must not hide the saved settings. */
let lastDepartment: number | null | undefined

export function defaultColumns(available: MemberColumn[]): string[] {
  return ['age', 'group', 'status', 'departments'].filter((key) => available.some((column) => column.key === key))
}

/**
 * State of the member table: columns, their filters, order, page and the active view.
 *
 * It lives in the URL (shareable, survives reload) and is saved per account and department.
 * Call `restore` once the available columns are known, before the first `loadData`.
 */
export function useMembersTableState(
  available: () => MemberColumn[],
  views: () => MemberTableView[],
  /** Columns shown besides the chosen ones (phone cards); their optional fields are requested too. */
  extraColumns: () => MemberColumn[] = () => [],
) {
  const membersStore = useMembersStore()
  const { getInt, getString, syncToUrl } = useQueryTableState()
  const route = useRoute()
  const departmentsStore = useDepartmentsStore()
  const preferences = useListPreferencesStore()

  const department = departmentsStore.activeDepartmentId
  const fromUrl = lastDepartment === undefined || lastDepartment === department
  lastDepartment = department

  const search = ref(fromUrl ? getString('search') : '')
  const filters = ref<MemberTableFilters>(fromUrl ? urlFilters() : {})
  const columnKeys = ref<string[]>([])
  const activeView = ref('standard')
  const lazyParams = reactive<MemberLazyParams>({
    first: fromUrl ? getInt('offset', 0) : 0,
    rows: fromUrl ? getInt('rows', 20) : 20,
    sortField: fromUrl ? getString('sortField', DEFAULT_SORT.sortField) : DEFAULT_SORT.sortField,
    sortOrder: fromUrl && getInt('sortOrder', 1) === -1 ? -1 : 1,
  })

  function urlFilters(): MemberTableFilters {
    const entries = Object.entries(route.query).filter(([key, value]) => !RESERVED.has(key) && typeof value === 'string' && value)
    return Object.fromEntries(entries) as MemberTableFilters
  }

  const visibleColumns = computed(() =>
    columnKeys.value
      .map((key) => available().find((column) => column.key === key))
      .filter((column): column is MemberColumn => column !== undefined),
  )

  /** Filters on offer: those of the shown columns, plus hidden ones still in effect. */
  const filterColumns = computed(() => {
    const withFilter = visibleColumns.value.filter((column) => column.filter)
    const hidden = available().filter((column) => !columnKeys.value.includes(column.key))
    // One qualification on show makes the combined filter over several of them useful as well.
    const showsQualification = withFilter.some((column) => column.filter?.kind === 'qualification')
    return [
      ...withFilter,
      ...hidden.filter(
        (column) =>
          (showsQualification && column.filter?.kind === 'qualifications') || filterKeys(column).some((key) => filters.value[key]),
      ),
    ]
  })

  const sortColumns = computed(() => [NAME_COLUMN, ...visibleColumns.value.filter((column) => column.sortField)])

  // ── Views ────────────────────────────────────────────────────────────

  function snapshot(): Required<MemberViewData> {
    return {
      columns: [...columnKeys.value],
      filters: storableFilters(available(), filters.value),
      sortField: lazyParams.sortField,
      sortOrder: lazyParams.sortOrder,
    }
  }

  const currentView = computed(() => views().find((view) => view.key === activeView.value) ?? views()[0])

  const viewChanged = computed(() => {
    const view = currentView.value
    if (!view) return false
    const saved = known(view.data)
    const now = snapshot()
    const sameFilters = (a: MemberTableFilters, b: MemberTableFilters) => {
      const keys = Object.keys(a)
      return keys.length === Object.keys(b).length && keys.every((key) => a[key] === b[key])
    }
    return (
      saved.columns.join() !== now.columns.join() ||
      saved.sortField !== now.sortField ||
      saved.sortOrder !== now.sortOrder ||
      !sameFilters(saved.filters, now.filters)
    )
  })

  /** `data` without columns, filters and sort orders this account cannot use (any more). */
  function known(data: MemberViewData): Required<MemberViewData> {
    const columns = available()
    const keys = (data.columns ?? defaultColumns(columns)).filter((key) => columns.some((column) => column.key === key))
    const sortable = !data.sortField || data.sortField === 'lastname' || columns.some((column) => column.sortField === data.sortField)
    return {
      columns: keys,
      filters: pruneFilters(columns, data.filters ?? {}),
      sortField: (sortable && data.sortField) || DEFAULT_SORT.sortField,
      sortOrder: sortable && data.sortOrder === -1 ? -1 : 1,
    }
  }

  function take(data: MemberViewData) {
    const next = known(data)
    columnKeys.value = next.columns
    filters.value = next.filters
    lazyParams.sortField = next.sortField
    lazyParams.sortOrder = next.sortOrder
  }

  /** Returns whether every filter of the view works for this account (rights, deleted choices). */
  function applyView(key: string): boolean {
    const view = views().find((entry) => entry.key === key)
    if (!view) return true
    activeView.value = key
    take(view.data)
    changed()
    return Object.keys(view.data.filters).every((name) => filters.value[name])
  }

  // ── Restore and persist ──────────────────────────────────────────────

  async function restore() {
    const urlColumns = getString('columns')
    const named = getString('view', 'standard')
    const base = views().find((view) => view.key === named)
    const urlHasState =
      fromUrl && Object.keys(route.query).some((key) => key !== 'search' && key !== 'offset' && key !== 'department')
    if (urlHasState) {
      activeView.value = base ? named : 'standard'
      take({
        columns: urlColumns ? urlColumns.split(',') : base?.data.columns,
        filters: filters.value,
        sortField: lazyParams.sortField,
        sortOrder: lazyParams.sortOrder,
      })
      syncUrl()
      return
    }
    const saved = await preferences.load('members', department)
    // Settings from before the column choice hold one status, group and gender each.
    const legacy: MemberTableFilters = {}
    if (saved.status) legacy.status = String(saved.status)
    if (saved.group) legacy.group = String(saved.group)
    if (saved.gender) legacy.gender = saved.gender
    if (saved.activeView && views().some((view) => view.key === saved.activeView)) activeView.value = saved.activeView
    if (saved.rows) lazyParams.rows = saved.rows
    take({
      columns: saved.columns,
      filters: saved.filters ?? legacy,
      sortField: saved.sortField,
      sortOrder: saved.sortOrder,
    })
    syncUrl()
  }

  function syncUrl() {
    const standard = columnKeys.value.join() === defaultColumns(available()).join()
    syncToUrl(
      {
        ...filters.value,
        search: search.value,
        columns: standard ? '' : columnKeys.value.join(','),
        view: activeView.value,
        offset: lazyParams.first,
        rows: lazyParams.rows,
        sortField: lazyParams.sortField,
        sortOrder: lazyParams.sortOrder,
      },
      URL_DEFAULTS,
    )
  }

  function persist() {
    syncUrl()
    if (saveDebounce) clearTimeout(saveDebounce)
    saveDebounce = setTimeout(() => {
      void preferences.save('members', department, { ...snapshot(), rows: lazyParams.rows, activeView: activeView.value })
    }, 800)
  }

  // ── Requests ─────────────────────────────────────────────────────────

  /** Filters and order of the list, without the page. */
  function listParams(): MemberListParams {
    return {
      ...filters.value,
      search: search.value.trim() || undefined,
      ordering: lazyParams.sortOrder === -1 ? `-${lazyParams.sortField}` : lazyParams.sortField,
    }
  }

  /** Optional fields the list has to send for what is on show. */
  function includes(): string[] {
    return [...new Set([...visibleColumns.value, ...extraColumns()].flatMap((column) => column.include ?? []))].sort()
  }

  function loadData() {
    const include = includes().join(',')
    // The store keeps the error for the list; nothing else to do here.
    return membersStore
      .fetchMembers({ offset: lazyParams.first, limit: lazyParams.rows, include: include || undefined, ...listParams() })
      .catch(() => undefined)
  }

  /** After any change of what is listed: back to page one, remember, reload. */
  function changed() {
    lazyParams.first = 0
    persist()
    void loadData()
  }

  function changedSoon() {
    if (filterDebounce) clearTimeout(filterDebounce)
    filterDebounce = setTimeout(changed, 400)
  }

  // ── Changes from the page ────────────────────────────────────────────

  function onPage(event: { first: number; rows: number }) {
    lazyParams.first = event.first
    lazyParams.rows = event.rows
    persist()
    void loadData()
  }

  function setSort(field: string | undefined, order: number | null | undefined) {
    lazyParams.sortField = field || DEFAULT_SORT.sortField
    lazyParams.sortOrder = order === -1 ? -1 : 1
    changed()
  }

  function onSort(event: import('primevue/datatable').DataTableSortEvent) {
    setSort(typeof event.sortField === 'string' && event.sortOrder ? event.sortField : undefined, event.sortOrder)
  }

  function setSearch(value: string) {
    search.value = value
    changedSoon()
  }

  function setFilters(next: MemberTableFilters) {
    filters.value = Object.fromEntries(Object.entries(next).filter(([, value]) => value !== ''))
    changedSoon()
  }

  function resetFilters() {
    if (filterDebounce) clearTimeout(filterDebounce)
    search.value = ''
    filters.value = {}
    changed()
  }

  function setColumns(keys: string[]) {
    const before = new Set(includes())
    columnKeys.value = keys
    const sorted = available().find((column) => column.sortField === lazyParams.sortField)
    // An order nobody can see is confusing; go back to the name.
    if (sorted && !keys.includes(sorted.key)) {
      setSort(undefined, 1)
      return
    }
    persist()
    // Moving or hiding needs no request; a new column may need data the rows do not have yet.
    if (includes().some((name) => !before.has(name))) void loadData()
  }

  /** Show `keys` in addition to the present columns. */
  function addColumns(keys: string[]) {
    setColumns([...columnKeys.value, ...keys.filter((key) => !columnKeys.value.includes(key))])
  }

  return {
    search,
    filters,
    columnKeys,
    visibleColumns,
    filterColumns,
    sortColumns,
    lazyParams,
    activeView,
    currentView,
    viewChanged,
    snapshot,
    applyView,
    restore,
    persist,
    listParams,
    loadData,
    onPage,
    onSort,
    setSort,
    setSearch,
    setFilters,
    resetFilters,
    setColumns,
    addColumns,
  }
}
