import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useSettingsStore } from '@/stores/settings'
import { moduleEnabled, useClientConfiguration, type ModuleKey } from '@/composables/useClientConfiguration'
import { installBackToClose } from '@/router/backToClose'
import { installPageTransitions } from '@/router/pageTransitions'
import { installReturnPlace } from '@/router/returnPlace'
import { installNavigationProgress } from '@/router/navigationProgress'
import { reloadOnMissingChunk } from '@/router/preload'
import { scrollBehavior } from '@/router/scroll'
import { inventoryPath, isInventoryTab } from '@/utils/inventoryPages'

const ensureClientConfiguration = () => useClientConfiguration().ensureLoaded()

// Before the router, whose own listener must not see a "back" that only closes a window.
installBackToClose()

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  scrollBehavior,
  routes: [
    {
      path: '/login',
      name: 'login',
      component: () => import('@/views/LoginView.vue'),
      meta: { requiresAuth: false }
    },
    // Fahrzeugbericht am Einsatztablet: ganzer Bildschirm, ohne Navigation
    {
      path: '/einsaetze/:id(\\d+)/fahrzeug/:line(\\d+)',
      name: 'vehicle-report',
      component: () => import('@/views/operations/VehicleReportView.vue'),
      meta: { requiresPerm: 'operations.view_operation', module: 'operations' }
    },
    {
      path: '/auth/oidc/callback',
      name: 'oidc-callback',
      component: () => import('@/views/OIDCCallbackView.vue'),
      meta: { requiresAuth: false }
    },
    {
      // Last page of the confirmation popup; reports to the main window.
      path: '/auth/oidc/step-up/done',
      name: 'oidc-step-up-done',
      component: () => import('@/views/OidcStepUpDoneView.vue'),
      meta: { requiresAuth: false }
    },
    {
      // Last page of a trial login from the SSO setup assistant.
      path: '/auth/oidc/test/done',
      name: 'oidc-trial-done',
      component: () => import('@/views/OidcStepUpDoneView.vue'),
      props: { trial: true },
      meta: { requiresAuth: false }
    },
    // Imprint and privacy notice: public, also without login (DSGVO / TMG).
    {
      path: '/impressum',
      name: 'legal-imprint',
      component: () => import('@/views/LegalPageView.vue'),
      props: { kind: 'imprint' },
      meta: { requiresAuth: false }
    },
    {
      path: '/datenschutz',
      name: 'legal-privacy',
      component: () => import('@/views/LegalPageView.vue'),
      props: { kind: 'privacy' },
      meta: { requiresAuth: false }
    },
    {
      path: '/nutzungsregeln',
      name: 'legal-portal-terms',
      component: () => import('@/views/LegalPageView.vue'),
      props: { kind: 'portal_terms' },
      meta: { requiresAuth: false }
    },
    {
      path: '/aufnahme',
      name: 'admission-public',
      component: () => import('@/views/public/AdmissionPublicView.vue'),
      meta: { requiresAuth: false }
    },
    {
      // Public form link: shared on websites and posters, so the slug may sit in the URL.
      path: '/aufnahme/f/:slug',
      name: 'admission-public-form',
      component: () => import('@/views/public/AdmissionPublicView.vue'),
      props: true,
      meta: { requiresAuth: false }
    },
    {
      path: '/aufnahme/pruefen/:id',
      name: 'admission-verify',
      component: () => import('@/views/public/AdmissionVerifyView.vue'),
      meta: { requiresAuth: false }
    },
    {
      path: '/passwort-festlegen',
      name: 'portal-invitation-accept',
      component: () => import('@/views/portal/InvitationAcceptView.vue'),
      meta: { requiresAuth: false }
    },
    {
      path: '/a/:token',
      name: 'quick-action',
      component: () => import('@/views/ActionLandingView.vue'),
      meta: { requiresAuth: false }
    },
    {
      // Login step for a pending staff account link (PORTAL-04.2, E13)
      path: '/konto-bestaetigen',
      name: 'account-link-confirm',
      component: () => import('@/views/AccountLinkConfirmView.vue'),
      meta: { requiresAuth: true }
    },
    {
      path: '/forgot-password',
      name: 'forgot-password',
      component: () => import('@/views/PasswordResetRequestView.vue'),
      meta: { requiresAuth: false }
    },
    {
      path: '/reset-password/:uid/:token',
      name: 'reset-password',
      component: () => import('@/views/PasswordResetConfirmView.vue'),
      meta: { requiresAuth: false }
    },
    {
      path: '/',
      component: () => import('@/components/layout/AppLayout.vue'),
      meta: { requiresAuth: true },
      children: [
        {
          path: '',
          name: 'dashboard',
          component: () => import('@/views/DashboardView.vue')
        },
        // Members
        {
          path: 'members',
          name: 'members',
          component: () => import('@/views/MembersView.vue'),
          meta: { requiresPerm: 'view_member' }
        },
        // Admissions (application forms, vouchers, applications)
        {
          path: 'aufnahme/formulare',
          name: 'admission-forms',
          component: () => import('@/views/admissions/AdmissionFormsView.vue'),
          meta: { requiresPerm: 'admissions.view_admissionform' }
        },
        {
          path: 'aufnahme/textbausteine',
          name: 'admission-text-blocks',
          component: () => import('@/views/admissions/TextBlocksView.vue'),
          meta: { requiresPerm: 'admissions.view_admissiontextblock' }
        },
        {
          path: 'aufnahme/formulare/:id(\\d+)',
          name: 'admission-form-builder',
          component: () => import('@/views/admissions/FormBuilderView.vue'),
          meta: { requiresPerm: 'admissions.view_admissionform' }
        },
        {
          path: 'mitglieder/jahresmeldung',
          name: 'annual-report',
          component: () => import('@/views/membership/AnnualReportView.vue'),
          meta: { requiresPerm: 'membership.view_annualreport', module: 'annual_report' }
        },
        {
          path: 'aufnahme/antraege',
          name: 'admission-applications',
          component: () => import('@/views/admissions/ApplicationsView.vue'),
          meta: { requiresPerm: 'admissions.view_application' }
        },
        {
          path: 'aufnahme/antraege/:id(\\d+)',
          name: 'admission-application',
          component: () => import('@/views/admissions/ApplicationDetailView.vue'),
          meta: { requiresPerm: 'admissions.view_application' }
        },
        {
          path: 'aufnahme/voucher',
          name: 'admission-vouchers',
          component: () => import('@/views/admissions/VouchersView.vue'),
          meta: { requiresPerm: 'admissions.view_admissionvoucher' }
        },
        {
          path: 'aufnahme/sitzungen',
          name: 'admission-meetings',
          component: () => import('@/views/admissions/MeetingsView.vue'),
          meta: { requiresPerm: 'admissions.view_committeemeeting' }
        },
        {
          path: 'groups',
          name: 'group-management',
          component: () => import('@/views/GroupManagementView.vue'),
          // A board of group columns: uses the full width of large screens.
          meta: { requiresPerm: 'members.view_group', wide: true }
        },
        // Lists
        {
          path: 'lists',
          name: 'lists',
          component: () => import('@/views/ListsView.vue'),
          meta: { requiresPerm: 'view_memberlist' }
        },
        {
          path: 'lists/:id',
          name: 'list-detail',
          component: () => import('@/views/ListDetailView.vue'),
          meta: { requiresPerm: 'view_memberlist' }
        },
        {
          path: 'lists/legacy-resolution',
          name: 'legacy-list-resolution',
          component: () => import('@/views/LegacyListResolutionView.vue'),
          meta: { requiresSuperuser: true }
        },
        {
          path: 'members/create',
          name: 'members-create',
          component: () => import('@/views/MemberEditView.vue')
        },
        {
          path: 'members/document-templates',
          name: 'document-templates',
          component: () => import('@/views/documents/DocumentTemplatesView.vue'),
          meta: { requiresPerm: 'documents.view_documenttemplate' }
        },
        {
          path: 'members/:id',
          name: 'member-detail',
          component: () => import('@/views/MemberDetailView.vue')
        },
        {
          path: 'members/:id/edit',
          name: 'member-edit',
          component: () => import('@/views/MemberEditView.vue')
        },
        // Parents
        {
          path: 'parents',
          name: 'parents',
          component: () => import('@/views/ParentsView.vue')
        },
        {
          path: 'parents/create',
          name: 'parents-create',
          component: () => import('@/views/ParentEditView.vue')
        },
        {
          path: 'parents/:id/edit',
          name: 'parent-edit',
          component: () => import('@/views/ParentEditView.vue')
        },
        {
          path: 'portal-verwaltung',
          name: 'portal-admin',
          component: () => import('@/views/portal-admin/PortalAdminView.vue'),
          meta: { requiresPerm: 'portal.invite_portal_account' }
        },
        {
          path: 'eingang',
          name: 'inbox',
          component: () => import('@/views/InboxView.vue')
        },
        // Emails
        {
          path: 'emails/compose',
          name: 'emails-compose',
          component: () => import('@/views/EmailComposeView.vue')
        },
        {
          path: 'emails/history',
          name: 'emails-history',
          component: () => import('@/views/EmailHistoryView.vue')
        },
        // Servicebook
        {
          path: 'servicebook',
          name: 'servicebook',
          component: () => import('@/views/ServicesListView.vue')
        },
        {
          path: 'servicebook/report',
          name: 'service-report',
          component: () => import('@/views/ServiceReportView.vue')
        },
        {
          path: 'servicebook/create',
          name: 'service-create',
          component: () => import('@/views/ServiceFormView.vue')
        },
        {
          path: 'servicebook/:id/edit',
          name: 'service-edit',
          // Same page as detail and attendance; it opens on "Dienstdaten".
          component: () => import('@/views/ServiceAttendanceView.vue')
        },
        {
          path: 'servicebook/:id(\\d+)',
          name: 'service-detail',
          component: () => import('@/views/ServiceAttendanceView.vue')
        },
        {
          path: 'servicebook/:id/attendance',
          name: 'service-attendance',
          component: () => import('@/views/ServiceAttendanceView.vue')
        },
        // Inventory - Stock Management & Loans
        {
          path: 'inventory',
          name: 'inventory',
          component: () => import('@/components/inventory/InventoryView.vue')
        },
        // Pages of the same component, so changing between them keeps the loaded data.
        ...(['lending', 'loans', 'stock', 'items', 'locations', 'categories', 'history', 'orders'] as const).map(tab => ({
          path: `inventory/${tab}`,
          name: `inventory-${tab}`,
          component: () => import('@/components/inventory/InventoryView.vue'),
          props: { tab }
        })),
        // Stocktaking (Inventur): counting is its own right, separate from the inventory module
        {
          path: 'inventur',
          name: 'stocktaking-list',
          component: () => import('@/views/stocktaking/StockCountsView.vue'),
          meta: { requiresPerm: 'stocktaking.view_stockcount' }
        },
        {
          path: 'inventur/:id(\\d+)',
          name: 'stocktaking-overview',
          component: () => import('@/views/stocktaking/StockCountOverviewView.vue'),
          meta: { requiresPerm: 'stocktaking.view_stockcount', fullWidth: true }
        },
        {
          path: 'inventur/:id(\\d+)/ort/:areaId(\\d+)',
          name: 'stocktaking-area',
          component: () => import('@/views/stocktaking/StockCountAreaView.vue'),
          meta: { requiresPerm: 'stocktaking.count_stockcount', fullWidth: true }
        },
        {
          path: 'inventur/:id(\\d+)/ort/:areaId(\\d+)/abgleich',
          name: 'stocktaking-finish-area',
          component: () => import('@/views/stocktaking/StockCountFinishView.vue'),
          meta: { requiresPerm: 'stocktaking.count_stockcount', fullWidth: true }
        },
        {
          path: 'inventur/:id(\\d+)/artikel/:itemId(\\d+)',
          name: 'stocktaking-article',
          component: () => import('@/views/stocktaking/StockCountArticleView.vue'),
          meta: { requiresPerm: 'stocktaking.count_stockcount', fullWidth: true }
        },
        {
          path: 'inventur/:id(\\d+)/artikel/:itemId(\\d+)/abgleich',
          name: 'stocktaking-finish-article',
          component: () => import('@/views/stocktaking/StockCountFinishView.vue'),
          meta: { requiresPerm: 'stocktaking.count_stockcount', fullWidth: true }
        },
        {
          path: 'inventur/:id(\\d+)/scan',
          name: 'stocktaking-scan',
          component: () => import('@/views/stocktaking/StockCountScanView.vue'),
          meta: { requiresPerm: 'stocktaking.count_stockcount', fullWidth: true }
        },
        {
          path: 'inventur/:id(\\d+)/zaehlplatz',
          name: 'stocktaking-desk',
          component: () => import('@/views/stocktaking/StockCountDeskView.vue'),
          meta: { requiresPerm: 'stocktaking.count_stockcount' }
        },
        {
          path: 'inventur/:id(\\d+)/pruefung',
          name: 'stocktaking-review',
          component: () => import('@/views/stocktaking/StockCountReviewView.vue'),
          meta: { requiresPerm: 'stocktaking.book_stockcount' }
        },
        {
          path: 'inventur/:id(\\d+)/drucken',
          name: 'stocktaking-print',
          component: () => import('@/views/stocktaking/StockCountPrintView.vue'),
          meta: { requiresPerm: 'stocktaking.count_stockcount' }
        },
        // Unfallmeldungen: melden und lesen sind getrennte Rechte, die Liste erklärt das selbst
        {
          path: 'unfallmeldungen',
          name: 'accidents',
          component: () => import('@/views/accidents/AccidentsView.vue'),
          meta: { module: 'accidents' }
        },
        {
          path: 'unfallmeldungen/neu',
          name: 'accident-new',
          component: () => import('@/views/accidents/AccidentFormView.vue'),
          meta: { requiresPerm: 'accidents.add_accidentreport', module: 'accidents' }
        },
        {
          path: 'unfallmeldungen/:id(\\d+)',
          name: 'accident',
          component: () => import('@/views/accidents/AccidentDetailView.vue'),
          meta: { requiresPerm: 'accidents.view_accidentreport', module: 'accidents' }
        },
        // Einsätze: Liste, Gesamtbericht, Auswertung und Berichtsvorlagen
        {
          path: 'einsaetze',
          name: 'operations',
          component: () => import('@/views/operations/OperationsView.vue'),
          meta: { requiresPerm: 'operations.view_operation', module: 'operations' }
        },
        {
          path: 'einsaetze/:id(\\d+)',
          name: 'operation-detail',
          component: () => import('@/views/operations/OperationDetailView.vue'),
          meta: { requiresPerm: 'operations.view_operation', module: 'operations' }
        },
        {
          path: 'einsaetze/:id(\\d+)/drucken',
          name: 'operation-print',
          component: () => import('@/views/operations/OperationPrintView.vue'),
          meta: { requiresPerm: 'operations.view_operation', module: 'operations' }
        },
        {
          path: 'einsaetze/auswertung',
          name: 'operation-statistics',
          component: () => import('@/views/operations/OperationStatisticsView.vue'),
          meta: { requiresPerm: 'operations.view_operation', module: 'operations' }
        },
        {
          path: 'einsaetze/sitzplaene',
          name: 'seat-plans',
          component: () => import('@/views/operations/SeatPlansView.vue'),
          meta: { requiresPerm: 'operations.change_seatplan', module: 'operations' }
        },
        {
          path: 'einsaetze/vorlagen',
          name: 'report-templates',
          component: () => import('@/views/operations/ReportTemplatesView.vue'),
          meta: { requiresPerm: 'operations.change_reporttemplate', module: 'operations' }
        },
        {
          path: 'einsaetze/vorlagen/:id(\\d+)',
          name: 'report-template',
          component: () => import('@/views/operations/ReportTemplateEditorView.vue'),
          meta: { requiresPerm: 'operations.change_reporttemplate', module: 'operations' }
        },
        {
          path: 'einweisungen',
          name: 'briefings',
          component: () => import('@/views/operations/BriefingsView.vue'),
          meta: { requiresPerm: 'operations.view_briefing', module: 'briefings' }
        },
        // Ehrungen und Beförderungen: fällige Mitglieder nach den Regeln aus MPF
        {
          path: 'mitglieder/ehrungen',
          name: 'awards',
          component: () => import('@/views/members/AwardsView.vue'),
          meta: { requiresPerm: 'members.view_event', module: 'awards' }
        },
        // Adressbuch (Behörden, Firmen, Hersteller, Prüfstellen, Lieferanten) - mit MPF abgeglichen
        {
          path: 'adressbuch',
          name: 'contacts',
          component: () => import('@/views/contacts/ContactsView.vue'),
          meta: { requiresPerm: 'contacts.view_contact', module: 'contacts' }
        },
        // Geräte & PSA: Einzelstücke mit Prüfpflicht (getrennt von der Kleiderkammer)
        {
          path: 'geraete',
          component: () => import('@/views/equipment/EquipmentArea.vue'),
          meta: { requiresPerm: 'equipment.view_asset', module: 'equipment' },
          children: [
            {
              path: '',
              name: 'equipment-overview',
              component: () => import('@/views/equipment/EquipmentOverviewView.vue'),
              meta: { requiresPerm: 'equipment.view_asset' }
            },
            {
              path: 'bestand',
              name: 'equipment-stock',
              component: () => import('@/views/equipment/EquipmentStockView.vue'),
              meta: { requiresPerm: 'equipment.view_asset' }
            },
            {
              path: 'sets',
              name: 'equipment-sets',
              component: () => import('@/views/equipment/SetsView.vue'),
              meta: { requiresPerm: 'equipment.view_asset' }
            },
            {
              path: 'pruefungen',
              name: 'equipment-due',
              component: () => import('@/views/equipment/DueListView.vue'),
              meta: { requiresPerm: 'equipment.view_assetinspection' }
            },
            {
              path: 'fahrzeuge',
              name: 'equipment-vehicles',
              component: () => import('@/views/equipment/EquipmentVehiclesView.vue'),
              meta: { requiresPerm: 'equipment.view_asset' }
            },
            {
              path: 'pruefbericht',
              name: 'equipment-report-import',
              component: () => import('@/views/equipment/ReportImportView.vue'),
              meta: { requiresPerm: 'equipment.add_assetinspection' }
            },
            {
              path: 'stammdaten',
              name: 'equipment-masterdata',
              redirect: { name: 'equipment-inspection-types' }
            },
            {
              path: 'stammdaten/pruefarten',
              name: 'equipment-inspection-types',
              component: () => import('@/views/equipment/InspectionTypesView.vue'),
              meta: { requiresPerm: 'equipment.view_inspectiontype' }
            },
            {
              path: 'stammdaten/auswahllisten',
              name: 'equipment-value-lists',
              component: () => import('@/views/equipment/ValueListsView.vue'),
              meta: { requiresPerm: 'catalogs.view_valuelistentry' }
            },
            {
              path: 'stammdaten/artikel',
              name: 'equipment-articles',
              component: () => import('@/views/equipment/ArticlesView.vue'),
              meta: { requiresPerm: 'equipment.view_asset' }
            },
            {
              path: 'stammdaten/gruppen',
              name: 'equipment-groups',
              component: () => import('@/views/equipment/EquipmentGroupsView.vue'),
              meta: { requiresPerm: 'equipment.view_asset' }
            },
            {
              path: 'stammdaten/raeume',
              name: 'equipment-rooms',
              component: () => import('@/views/equipment/StorageRoomsView.vue'),
              meta: { requiresPerm: 'equipment.view_asset' }
            }
          ]
        },
        {
          path: 'werkstaetten',
          name: 'workshops',
          component: () => import('@/views/equipment/WorkshopsView.vue'),
          meta: { requiresPerm: 'equipment.view_asset', module: 'equipment' }
        },
        {
          path: 'werkstaetten/ruecklauf',
          name: 'workshop-return',
          component: () => import('@/views/equipment/WorkshopReturnView.vue'),
          meta: { requiresPerm: 'equipment.change_asset', module: 'equipment' }
        },
        {
          path: 'werkstaetten/pruefkalender',
          name: 'workshop-calendar',
          component: () => import('@/views/equipment/InspectionCalendarView.vue'),
          meta: { requiresPerm: 'equipment.view_asset', module: 'equipment' }
        },
        {
          path: 'werkstaetten/serienpruefung',
          name: 'workshop-series',
          component: () => import('@/views/equipment/SerialInspectionView.vue'),
          meta: { requiresPerm: 'equipment.add_assetinspection', module: 'equipment' }
        },
        {
          path: 'werkstaetten/:id(\\d+)',
          name: 'workshop-board',
          component: () => import('@/views/equipment/WorkshopBoardView.vue'),
          meta: { requiresPerm: 'equipment.view_asset', module: 'equipment' }
        },
        {
          path: 'geraete/finden',
          name: 'equipment-find',
          component: () => import('@/views/equipment/FindView.vue'),
          meta: { requiresPerm: 'equipment.view_asset', module: 'equipment' }
        },
        {
          path: 'geraete/etiketten',
          name: 'equipment-labels',
          component: () => import('@/views/equipment/LabelsView.vue'),
          meta: { requiresPerm: 'equipment.view_asset', module: 'equipment' }
        },
        {
          path: 'geraete/laufzettel',
          name: 'equipment-route-sheet',
          component: () => import('@/views/equipment/RouteSheetView.vue'),
          meta: { requiresPerm: 'equipment.view_assetinspection', module: 'equipment' }
        },
        // Orders - a page of the area Material
        {
          path: 'orders',
          name: 'orders',
          component: () => import('@/components/inventory/InventoryView.vue'),
          props: { tab: 'orders' }
        },
        {
          path: 'orders/analytics',
          name: 'orders-analytics',
          component: () => import('@/components/orders/AnalyticsView.vue')
        },
        {
          path: 'orders/quick',
          name: 'orders-quick',
          component: () => import('@/views/QuickOrderView.vue')
        },
        {
          path: 'orders/create',
          name: 'orders-create',
          component: () => import('@/components/orders/OrderFormView.vue')
        },
        {
          path: 'orders/:id',
          name: 'order-detail',
          component: () => import('@/components/orders/OrderDetailView.vue'),
          props: (route) => ({ orderId: Number(route.params.id) })
        },
        {
          path: 'orders/:id/edit',
          name: 'order-edit',
          component: () => import('@/components/orders/OrderFormView.vue'),
          props: (route) => ({ orderId: Number(route.params.id) })
        },
        {
          path: 'qualifications',
          name: 'qualifications',
          component: () => import('@/views/qualifications/QualificationsDashboardView.vue')
        },
        {
          path: 'qualifications/types',
          name: 'qualification-types',
          component: () => import('@/views/qualifications/QualificationTypesManagementView.vue')
        },
        {
          // One course for several people; ?art= type, ?person= member, ?dienst= service book entry
          path: 'qualifications/sammelerfassung',
          name: 'qualification-bulk',
          component: () => import('@/views/qualifications/BulkQualificationView.vue'),
          meta: { requiresPerm: 'qualifications.add_qualification' }
        },
        {
          path: 'qualifications/eingereicht',
          name: 'evidence-submissions',
          component: () => import('@/views/qualifications/EvidenceSubmissionsView.vue'),
          meta: { requiresPerm: 'qualifications.add_qualification', module: 'readiness' }
        },
        {
          path: 'qualifications/create',
          name: 'qualification-create',
          component: () => import('@/views/qualifications/QualificationCreateView.vue')
        },
        {
          path: 'qualifications/:id/edit',
          name: 'qualification-edit',
          component: () => import('@/views/qualifications/QualificationEditView.vue')
        },
        {
          path: 'qualifications/:id',
          name: 'qualification-detail',
          component: () => import('@/views/qualifications/QualificationDetailView.vue')
        },
        {
          path: 'qualifications/specialtasks/types',
          name: 'specialtask-types',
          component: () => import('@/views/qualifications/SpecialTaskTypesManagementView.vue')
        },
        {
          path: 'qualifications/specialtasks/create',
          name: 'specialtask-create',
          component: () => import('@/views/qualifications/SpecialTaskCreateView.vue')
        },
        {
          path: 'qualifications/specialtasks/:id/edit',
          name: 'specialtask-edit',
          component: () => import('@/views/qualifications/SpecialTaskEditView.vue')
        },
        {
          path: 'qualifications/specialtasks/:id',
          name: 'specialtask-detail',
          component: () => import('@/views/qualifications/SpecialTaskDetailView.vue')
        },
        // E-mail template editors: workspaces outside the settings layout, so they can use the full width.
        {
          path: 'settings/email-templates/new',
          name: 'email-template-new',
          component: () => import('@/views/EmailTemplateEditorView.vue'),
          meta: { requiresSettings: true, fullWidth: true, workspace: true },
          props: { templateId: null }
        },
        {
          path: 'settings/email-templates/:id(\\d+)',
          name: 'email-template-edit',
          component: () => import('@/views/EmailTemplateEditorView.vue'),
          meta: { requiresSettings: true, fullWidth: true, workspace: true },
          props: (route) => ({ templateId: Number(route.params.id) })
        },
        {
          path: 'settings/email-layouts/:layoutType(general|important|events)',
          name: 'email-layout-edit',
          component: () => import('@/views/EmailLayoutEditorView.vue'),
          meta: { requiresSettings: true, fullWidth: true, workspace: true },
          props: true
        },
        {
          path: 'settings',
          component: () => import('@/views/SettingsView.vue'),
          meta: { requiresSettings: true },
          children: [
            {
              path: '',
              name: 'settings-index',
              component: () =>
                import('@/components/settings/organisms/SettingsOverview.vue'),
              meta: { requiresSettings: false },
            },
            // Everyone sees the own rights here; the store and the backend decide what else is shown.
            // The parameters are not called "id": choosing another entry must not rebuild the page (AppLayout).
            {
              path: 'people/:personId(\\d+|neu)?',
              name: 'settings-people',
              component: () => import('@/components/admin/organisms/PeopleSection.vue'),
              meta: { requiresSettings: false, ownHeader: true },
            },
            {
              path: 'roles/:roleId(\\d+|neu)?',
              name: 'settings-roles',
              component: () => import('@/components/rights/organisms/RolesSection.vue'),
              meta: { requiresSettings: false, ownHeader: true, requiresPerm: 'departments.view_roletemplate' },
            },
            {
              path: 'departments/:departmentId(\\d+)?',
              name: 'settings-departments',
              component: () => import('@/components/admin/organisms/DepartmentsSection.vue'),
              meta: { requiresSettings: false, ownHeader: true, requiresPerm: 'users.view_customuser' },
            },
            {
              path: 'log',
              name: 'log',
              component: () => import('@/views/LogView.vue'),
              meta: { requiresSettings: false, ownHeader: true, requiresStaff: true, requiresPerm: 'members.view_event' },
            },
            { path: 'setup', name: 'settings-setup', component: () => import('@/components/settings/organisms/sections/SetupSection.vue') },
            { path: 'catalog', name: 'settings-catalog', component: () => import('@/components/settings/organisms/sections/CatalogSection.vue') },
            { path: 'operations', name: 'settings-operations', component: () => import('@/components/settings/organisms/sections/OperationsSection.vue') },
            ...['training', 'vocabulary', 'login', 'security', 'push', 'modules'].map(kind => ({
              path: kind, name: `settings-${kind}`, props: { kind },
              component: () => import('@/components/settings/organisms/sections/ConfigurationSection.vue'),
            })),
            {
              path: 'general',
              name: 'settings-general',
              component: () =>
                import('@/components/settings/organisms/sections/GeneralSection.vue'),
            },
            {
              path: 'email',
              name: 'settings-email',
              component: () =>
                import('@/components/settings/organisms/sections/EmailSection.vue'),
            },
            {
              path: 'email-templates',
              name: 'settings-email-templates',
              component: () =>
                import('@/components/settings/organisms/sections/EmailTemplatesSection.vue'),
            },
            {
              path: 'member',
              name: 'settings-member',
              component: () =>
                import('@/components/settings/organisms/sections/MemberSection.vue'),
            },
            {
              path: 'service',
              name: 'settings-service',
              component: () =>
                import('@/components/settings/organisms/sections/ServiceSection.vue'),
            },
            {
              path: 'order',
              name: 'settings-order',
              component: () =>
                import('@/components/settings/organisms/sections/OrderSection.vue'),
            },
            {
              path: 'privacy',
              name: 'settings-privacy',
              component: () =>
                import('@/components/settings/organisms/sections/PrivacySection.vue'),
            },
            {
              path: 'ldap',
              name: 'settings-ldap',
              component: () =>
                import('@/components/settings/organisms/sections/LdapSection.vue'),
            },
            {
              path: 'oidc',
              name: 'settings-oidc',
              component: () =>
                import('@/components/settings/organisms/sections/OidcSection.vue'),
            },
            {
              path: 'oidc/setup',
              name: 'settings-oidc-setup',
              component: () =>
                import('@/components/settings/sso/organisms/SsoSetupWizard.vue'),
              meta: { settingsSection: 'oidc' },
            },
          ],
        },
        // Former addresses of the accounts, roles and departments pages.
        {
          path: 'users',
          redirect: (to) => {
            const page = { templates: 'roles', departments: 'departments' }[String(to.query.tab)] ?? 'people'
            return { path: `/settings/${page}`, query: {} }
          }
        },
        {
          path: 'roles/mpf',
          name: 'mpf-accounts',
          component: () => import('@/views/MpfAccountsView.vue'),
          meta: { requiresPerm: 'departments.can_assign_roles', module: 'mpf' }
        },
        {
          path: 'verwaltung/mpf',
          name: 'mpf-connection',
          component: () => import('@/views/MpfConnectionView.vue'),
          meta: { requiresPerm: 'external_sync.view_syncjob', module: 'mpf' }
        },
        { path: 'roles', redirect: '/settings/people' },
        { path: 'role-templates', redirect: '/settings/roles' },
        { path: 'departments', redirect: '/settings/departments' },
        { path: 'log', redirect: '/settings/log' },
        // Own area of staff accounts linked to their member/parent record (PORTAL-04.3)
        { path: 'ich', redirect: '/ich/dienste' },
        {
          path: 'ich/:section(dienste|daten|nachweise|kinder)',
          name: 'own-area',
          component: () => import('@/views/own/OwnAreaView.vue'),
          meta: { ownArea: true },
          props: route => ({ section: route.params.section })
        },
        {
          // Target of push messages and the calendar subscription (issue #57)
          path: 'ich/dienste/:id(\\d+)',
          name: 'own-duty',
          component: () => import('@/views/own/DutyDetailView.vue'),
          props: route => ({ id: Number(route.params.id) })
        },
        {
          path: 'profile',
          name: 'profile',
          component: () => import('@/views/ProfileView.vue')
        },
        // Training / Ausbildungsplanung
        {
          path: 'training',
          name: 'training',
          component: () => import('@/views/training/TrainingCalendarView.vue'),
          // UX-09: the month view uses the full width of large screens.
          meta: { wide: true }
        },
        {
          path: 'training/library',
          name: 'training-library',
          component: () => import('@/views/training/LibraryView.vue'),
          // Block list next to the editor: uses the full width of large screens.
          meta: { wide: true }
        },
        {
          path: 'training/library/new',
          name: 'training-library-new',
          component: () => import('@/views/training/LibraryBlockEditView.vue'),
          props: (route) => ({ initialTitle: typeof route.query.title === 'string' ? route.query.title : '' })
        },
        {
          path: 'training/library/:id(\\d+)/edit',
          name: 'training-library-edit',
          component: () => import('@/views/training/LibraryBlockEditView.vue'),
          props: (route) => ({ blockId: Number(route.params.id) })
        },
        {
          path: 'training/sessions/:id/plan',
          name: 'training-planner',
          component: () => import('@/views/training/TrainingPlannerView.vue'),
          meta: { fullWidth: true, workspace: true },
          // Phones and tablets get the plan for reading; "Plan bearbeiten" opens the editor.
          beforeEnter: (to) => {
            if (to.query.edit === '1' || !window.matchMedia('(pointer: coarse)').matches) return true
            return { name: 'training-mobile', params: { id: to.params.id } }
          },
          props: (route) => ({ sessionId: Number(route.params.id) })
        },
        {
          path: 'training/sessions/:id/mobile',
          name: 'training-mobile',
          component: () => import('@/views/training/TrainingMobilePlannerView.vue'),
          meta: { fullWidth: true, workspace: true }
        },
        {
          path: 'training/sessions/:id(\\d+)/participation',
          name: 'training-participation',
          component: () => import('@/views/training/TrainingParticipationView.vue'),
          meta: { fullWidth: true, workspace: true },
          props: (route) => ({ sessionId: Number(route.params.id) })
        },
        {
          path: 'training/sessions/:id(\\d+)/participation/settings',
          name: 'training-participation-settings',
          component: () => import('@/views/training/TrainingParticipationSettingsView.vue'),
          meta: { fullWidth: true, workspace: true },
          props: (route) => ({
            sessionId: Number(route.params.id),
            section: typeof route.query.section === 'string' ? route.query.section : undefined,
          })
        },
        {
          path: 'training/sessions/:id/handout',
          name: 'training-handout',
          component: () => import('@/views/training/TrainingHandoutView.vue'),
          props: (route) => ({ sessionId: Number(route.params.id) })
        }
      ]
    },
    // Field execution on the phone — full-screen, read-only (TRAIN-04)
    {
      path: '/training/sessions/:id/run',
      name: 'training-run',
      component: () => import('@/views/training/TrainingRunView.vue'),
      meta: { requiresAuth: true },
      props: (route) => ({ sessionId: Number(route.params.id) })
    },
    // Portal for parents and members; separate shell, no staff modules
    {
      path: '/portal',
      component: () => import('@/views/portal/PortalLayout.vue'),
      meta: { requiresAuth: true, portal: true },
      children: [
        { path: '', name: 'portal-home', component: () => import('@/views/portal/PortalHomeView.vue') },
        { path: 'termine', name: 'portal-sessions', component: () => import('@/views/portal/PortalSessionsView.vue') },
        { path: 'termine/:id(\\d+)', name: 'portal-session', component: () => import('@/views/portal/PortalSessionDetailView.vue'), props: route => ({ id: Number(route.params.id) }) },
        { path: 'rueckmeldungen', name: 'portal-feedback', component: () => import('@/views/portal/PortalFeedbackView.vue') },
        { path: 'daten', name: 'portal-data', component: () => import('@/views/portal/PortalDataView.vue') },
        { path: 'nachweise', name: 'portal-evidence', component: () => import('@/views/portal/PortalEvidenceView.vue') },
        { path: 'einwilligungen', name: 'portal-consents', component: () => import('@/views/portal/PortalConsentsView.vue') },
        { path: 'profil', name: 'portal-profile', component: () => import('@/views/portal/PortalProfileView.vue') }
      ]
    }
  ]
})

/**
 * Name and logo of the organisation, plus which settings this account may open. No page waits
 * for it: the title follows when it arrives. Asked once, not on every page change.
 */
async function loadGeneralSettings(settingsStore: ReturnType<typeof useSettingsStore>) {
  try {
    await settingsStore.fetchPermissions()
    if (settingsStore.canViewCategory('general')) await settingsStore.fetchCategorySettings('general')
  } catch (error) {
    // Silently fail - settings are optional
    console.warn('Failed to load general settings:', error)
  }
}

// Navigation guard
router.beforeEach(async (to, from, next) => {
  const authStore = useAuthStore()
  const settingsStore = useSettingsStore()
  const requiresAuth = to.meta.requiresAuth !== false
  const moduleKey = to.matched.map(record => record.meta.module as ModuleKey | undefined).find(Boolean)
  // Former addresses, still used by search hits and links in messages.
  if (to.name === 'inventory' && isInventoryTab(to.query.tab)) {
    const { tab, ...query } = to.query
    return next({ path: inventoryPath(tab), query, replace: true })
  }
  await authStore.initialize()

  if (requiresAuth && !authStore.isAuthenticated) {
    next(to.fullPath === '/' ? '/login' : { path: '/login', query: { next: to.fullPath } })
  } else if (to.path === '/login' && authStore.isAuthenticated) {
    next(authStore.isPortalAccount ? '/portal' : '/')
  } else if (authStore.isAuthenticated && authStore.isPortalAccount && requiresAuth && !to.matched.some(r => r.meta.portal)) {
    // Portal accounts never see staff routes.
    next('/portal')
  } else if (authStore.isAuthenticated && !authStore.isPortalAccount && to.matched.some(r => r.meta.portal)) {
    next('/')
  } else if (authStore.mfaSetupRequired && requiresAuth && to.path !== '/profile') {
    // Accounts with mandatory MFA can only reach the setup until it is done.
    next({ path: '/profile', query: { mfa: 'setup' } })
  } else if (
    authStore.accountLinkPending && !authStore.isPortalAccount && !authStore.accountLinkDeferred &&
    !authStore.mfaSetupRequired && requiresAuth && to.name !== 'account-link-confirm'
  ) {
    // A pending link waits for the account's decision before anything else (E13).
    next({ name: 'account-link-confirm', query: to.fullPath === '/' ? {} : { next: to.fullPath } })
  } else if (to.meta.ownArea && to.params.section !== 'dienste' && authStore.isAuthenticated && !authStore.hasOwnArea) {
    // "Meine Dienste" is open to every staff account: it may be asked as staff without a linked record.
    next('/')
  } else if (to.meta.requiresSettings && authStore.isAuthenticated) {
    try {
      // The settings page itself asks again; the known answer is enough to open it.
      if (!settingsStore.hasPermissions) await settingsStore.fetchPermissions()
      if (settingsStore.canViewAnySettings) next()
      else next('/')
    } catch { next('/') }
  } else if (to.meta.requiresStaff && authStore.isAuthenticated && !authStore.isOrgWide) {
    // Non-staff user trying to access a staff-only route → redirect to dashboard
    next('/')
  } else if (to.meta.requiresSuperuser && authStore.isAuthenticated && !authStore.user?.is_superuser) {
    next('/')
  } else if (authStore.isAuthenticated && moduleKey && !(await ensureClientConfiguration().then(() => moduleEnabled(moduleKey)))) {
    // Module switched off in the settings (CFG-MOD) → as if the page did not exist
    next('/')
  } else if (to.meta.requiresPerm && authStore.isAuthenticated && !authStore.hasPerm(to.meta.requiresPerm)) {
    // Missing permission for this route → redirect to dashboard
    next('/')
  } else {
    // The page asks for the module switches while it is set up, so they have to be there first (CFG-MOD).
    if (authStore.isAuthenticated && !authStore.mfaSetupRequired && !authStore.isPortalAccount) await ensureClientConfiguration()
    // Accounts that must still set up MFA get 403 for everything except the setup itself.
    if (
      authStore.isAuthenticated && !authStore.mfaSetupRequired && !authStore.isPortalAccount &&
      !settingsStore.general && !settingsStore.loading &&
      // Without the right to see them there is nothing to ask for again.
      (!settingsStore.hasPermissions || settingsStore.canViewCategory('general'))
    ) {
      void loadGeneralSettings(settingsStore)
    }
    next()
  }
})

installReturnPlace(router)
installNavigationProgress(router)
installPageTransitions(router)
reloadOnMissingChunk(router)

export default router
