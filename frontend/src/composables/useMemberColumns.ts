import { computed } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { useDepartmentsStore } from '@/stores/departments'
import { useMemberFieldsStore } from '@/stores/memberFields'
import { useMembersStore } from '@/stores/members'
import { useMemberViewsStore } from '@/stores/memberViews'
import { useQualificationsStore } from '@/stores/qualifications'
import type { MemberColumn, MemberTableFilters, MemberTableView } from '@/types/memberTable'
import { canExport } from '@/utils/exportPermission'
import { buildMemberColumns } from '@/utils/memberColumns'

/** Columns and views of the member table that fit this account, department and installation. */
export function useMemberColumns() {
  const auth = useAuthStore()
  const departments = useDepartmentsStore()
  const members = useMembersStore()
  const memberFields = useMemberFieldsStore()
  const qualifications = useQualificationsStore()
  const savedViews = useMemberViewsStore()

  /** Global right or a role in the active department (any department in "Alle Abteilungen"). */
  function can(permission: string) {
    const [app, codename] = permission.split('.') as [string, string]
    if (app === 'members') return canExport(auth.user, codename, departments.activeDepartmentId)
    return auth.hasPerm(permission)
  }

  const availableColumns = computed(() =>
    buildMemberColumns({
      statuses: members.statuses,
      groups: members.groups,
      departments: departments.departments,
      showDepartments: departments.isAllDepartments && departments.departments.length > 1,
      qualificationTypes: qualifications.qualificationTypes,
      definitions: memberFields.applicableTo(departments.activeDepartments.map((department) => department.id)),
      can,
    }),
  )

  const views = computed<MemberTableView[]>(() => {
    const has = (key: string) => availableColumns.value.some((column) => column.key === key)
    const preset = (key: string, name: string, icon: string, columns: string[], filters: MemberTableFilters = {}) => ({
      key, name, icon, builtIn: true, data: { columns: columns.filter(has), filters, sortField: 'lastname', sortOrder: 1 as const },
    })
    return [
      preset('standard', 'Standard', 'pi pi-table', ['age', 'group', 'status', 'departments']),
      ...(has('qualifications') ? [preset('training', 'Übungsplanung', 'pi pi-verified', ['age', 'group', 'qualifications'])] : []),
      ...(has('mobile') || has('parents') ? [preset('contacts', 'Kontakte', 'pi pi-phone', ['group', 'mobile', 'email', 'parents'])] : []),
      ...savedViews.views.map((view) => ({
        key: String(view.id),
        name: view.name,
        icon: 'pi pi-bookmark',
        builtIn: false,
        data: { columns: [], filters: {}, sortField: 'lastname', sortOrder: 1 as const, ...view.data },
      })),
    ]
  })

  async function loadColumns() {
    await Promise.all([
      members.fetchStatuses(),
      members.fetchGroups(),
      memberFields.ensureLoaded(),
      savedViews.fetchViews(departments.activeDepartmentId),
      departments.departments.length ? undefined : departments.fetchDepartments(),
      // Without the types the table only lacks their columns.
      can('qualifications.view_qualification') ? qualifications.fetchQualificationTypes().catch(() => undefined) : undefined,
    ])
  }

  // ── Excel export ───────────────────────────────────────────────────────

  const PARENT_COLUMNS = ['parent1_name', 'parent1_lastname', 'parent1_mobile', 'parent2_name', 'parent2_lastname', 'parent2_mobile']

  /** Export columns that show what `column` shows in the table. */
  function exportKeys(column: MemberColumn): string[] {
    return column.key === 'parents' ? PARENT_COLUMNS : [column.key]
  }

  /** Columns the export dialog does not know by itself. */
  const exportColumnGroups = computed(() => {
    const pick = (label: string, test: (column: MemberColumn) => boolean) => ({
      label,
      columns: availableColumns.value.filter(test).map(({ key, label }) => ({ key, label })),
    })
    return [
      pick('Mitgliedschaft', (column) => column.key === 'left_at'),
      pick('Qualifikationen', (column) => column.group === 'Qualifikationen'),
      pick('Zusatzangaben', (column) => column.group === 'Zusatzangaben'),
    ].filter((group) => group.columns.length)
  })

  return { availableColumns, views, loadColumns, exportColumnGroups, exportKeys }
}
