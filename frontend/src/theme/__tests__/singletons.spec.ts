import { describe, expect, it } from 'vitest'

/**
 * App.vue renders the one Toast and the one ungrouped question dialog. Extra
 * copies show every toast twice and stack identical questions.
 */
const sources = import.meta.glob('/src/**/*.{vue,ts}', { query: '?raw', import: 'default', eager: true }) as Record<string, string>

const filesWith = (pattern: RegExp, ...allowed: string[]) => Object.entries(sources)
  .filter(([file]) => !file.includes('/__tests__/') && !allowed.includes(file))
  .filter(([, source]) => pattern.test(source))
  .map(([file]) => file)
  .sort()

/**
 * Windows from before AppDialog. Do not add files here. Take a file out once it
 * uses AppDialog; the test below fails while a migrated file is still listed.
 */
const NOT_YET_ON_APP_DIALOG = [
  '/src/components/admin/organisms/DepartmentsSection.vue',
  '/src/components/common/FileViewer.vue',
  '/src/components/documents/molecules/DocumentTemplateDialog.vue',
  '/src/components/documents/organisms/DocumentGenerateDialog.vue',
  '/src/components/duties/CalendarOffer.vue',
  '/src/components/emails/organisms/EmailSendReview.vue',
  '/src/components/install/organisms/InstallGuideDialog.vue',
  '/src/components/inventory/molecules/CategoryFormDialog.vue',
  '/src/components/inventory/molecules/ItemFormDialog.vue',
  '/src/components/inventory/molecules/LocationFormDialog.vue',
  '/src/components/inventory/molecules/QuickLoanDialogV2.vue',
  '/src/components/inventory/molecules/QuickReturnDialog.vue',
  '/src/components/inventory/molecules/TransactionDialog.vue',
  '/src/components/layout/QuickModuleDialog.vue',
  '/src/components/lists/molecules/BulkPreviewDialog.vue',
  '/src/components/members/ParentContacts.vue',
  '/src/components/members/molecules/MemberDeletionDialog.vue',
  '/src/components/members/molecules/MemberExportDialog.vue',
  '/src/components/members/molecules/MemberLeaveDialog.vue',
  '/src/components/members/molecules/MembersViewMenu.vue',
  '/src/components/members/organisms/AccountLinkDialog.vue',
  '/src/components/members/organisms/IdCardPrintDialog.vue',
  '/src/components/members/profile/AttachmentsManager.vue',
  '/src/components/members/profile/QualificationsManager.vue',
  '/src/components/members/profile/SpecialTasksManager.vue',
  '/src/components/orders/OrderDetailView.vue',
  '/src/components/orders/molecules/OrderWorkflowQuickActions.vue',
  '/src/components/orders/molecules/SendSummaryDialog.vue',
  '/src/components/orders/molecules/UpdateItemStatusDialog.vue',
  '/src/components/participation/AssignmentBoard.vue',
  '/src/components/participation/ParticipationDialog.vue',
  '/src/components/participation/RegistrationsOverview.vue',
  '/src/components/participation/StaffResponsesPanel.vue',
  '/src/components/participation/StaffingTemplatePanel.vue',
  '/src/components/qualifications/organisms/AttachmentsSection.vue',
  '/src/components/rights/molecules/RolePickerDialog.vue',
  '/src/components/rights/organisms/PersonExceptionsCard.vue',
  '/src/components/search/organisms/GlobalSearch.vue',
  '/src/components/security/StepUpDialog.vue',
  '/src/components/settings/molecules/GroupPolicyConflictDialog.vue',
  '/src/components/settings/molecules/LdapSettingsForm.vue',
  '/src/components/settings/molecules/StaffCirclesCard.vue',
  '/src/components/settings/sso/organisms/OidcGroupMappings.vue',
  '/src/components/stocktaking/organisms/ArticlePicker.vue',
  '/src/views/EmailHistoryView.vue',
  '/src/views/GroupManagementView.vue',
  '/src/views/ListDetailView.vue',
  '/src/views/ListsView.vue',
  '/src/views/LogView.vue',
  '/src/views/MemberEditView.vue',
  '/src/views/MembersView.vue',
  '/src/views/portal-admin/AccessDetailDialog.vue',
  '/src/views/portal-admin/AccessTab.vue',
  '/src/views/portal-admin/ExtendDialog.vue',
  '/src/views/qualifications/QualificationTypesManagementView.vue',
  '/src/views/qualifications/SpecialTaskTypesManagementView.vue',
  '/src/views/stocktaking/StockCountsView.vue',
]

/** The same for the browser's own <dialog>, used by the admissions module. */
const NATIVE_DIALOGS = [
  '/src/components/admissions/molecules/AdmConfirmDialog.vue',
  '/src/components/admissions/organisms/ConsentKindDialog.vue',
  '/src/components/admissions/organisms/PublishDialog.vue',
  '/src/components/members/molecules/MemberFieldDialog.vue',
  '/src/views/admissions/AdmissionFormsView.vue',
  '/src/views/admissions/MeetingsView.vue',
  '/src/views/admissions/TextBlocksView.vue',
  '/src/views/admissions/VouchersView.vue',
]

describe('global overlays', () => {
  it('keeps the ungrouped Toast and question dialog in App.vue only', () => {
    expect(filesWith(/<Toast\s*\/>|<(App)?ConfirmDialog\s*\/>/, '/src/App.vue')).toEqual([])
  })

  it('asks questions through the shared AppConfirmDialog, never through the browser', () => {
    expect(filesWith(/window\.confirm\(|window\.prompt\(/)).toEqual([])
    expect(filesWith(/from 'primevue\/confirmdialog'/, '/src/components/common/AppConfirmDialog.vue')).toEqual([])
  })

  it('opens new windows through the shared AppDialog', () => {
    expect(filesWith(/from 'primevue\/dialog'/, '/src/components/common/AppDialog.vue')).toEqual(NOT_YET_ON_APP_DIALOG)
    expect(filesWith(/<dialog\b/)).toEqual(NATIVE_DIALOGS)
  })
})
