from rest_framework import routers

from accidents.api import AccidentViewSet
from admissions.api.viewsets.applications import ApplicationViewSet, CommitteeMeetingViewSet
from admissions.api.viewsets.forms import AdmissionFormViewSet, AdmissionTextBlockViewSet
from admissions.api.viewsets.public import PublicAdmissionViewSet
from admissions.api.viewsets.vouchers import AdmissionVoucherViewSet
from awards.api import ProposalViewSet, RuleViewSet
from catalogs.api import ValueListViewSet
from contacts.api import ContactViewSet, PlaceViewSet
from departments.api.viewsets.departments import DepartmentViewSet
from departments.api.viewsets.member_options import RoleMemberOptionsViewSet
from departments.api.viewsets.permission_catalog import PermissionCatalogViewSet
from departments.api.viewsets.role_assignments import RoleAssignmentViewSet
from departments.api.viewsets.role_templates import RoleTemplateViewSet
from departments.api.viewsets.user_department_roles import UserDepartmentRoleViewSet
from documents.api.viewsets import DocumentTemplateViewSet
from equipment.api.articles import ArticleViewSet
from equipment.api.documents import InspectionViewSet
from equipment.api.reports import InspectionReportViewSet
from equipment.api.rooms import StorageRoomViewSet
from equipment.api.sets import SetViewSet
from equipment.api.types import InspectionTypeViewSet
from equipment.api.viewsets import AssetViewSet, DueViewSet, EquipmentGroupViewSet
from equipment.api.work_orders import CylinderFillViewSet, WorkOrderViewSet
from equipment.api.workshops import VehicleLogViewSet, WorkshopViewSet
from external_sync.api import SyncJobViewSet, SyncRunViewSet
from external_sync.api.accounts import ExternalAccountViewSet
from inventory.api import (
    CategoryViewSet,
    ItemVariantViewSet,
    ItemViewSet,
    StockViewSet,
    StorageLocationViewSet,
    TransactionViewSet,
)
from members.api.viewsets import (
    AttachmentViewSet,
    EmailMessageViewSet,
    EventTypeViewSet,
    EventViewSet,
    GroupPolicyViewSet,
    GroupViewSet,
    MemberCardFieldsViewSet,
    MemberFieldDefinitionViewSet,
    MemberListViewSet,
    MemberViewSet,
    ParentViewSet,
    StatusViewSet,
)
from membership.api.viewsets.events import MembershipEventViewSet
from membership.api.viewsets.reports import AnnualReportViewSet, StatisticsProfileViewSet
from operations.api import (
    BriefingViewSet,
    OperationViewSet,
    ReportTemplateViewSet,
    ReportTextBlockViewSet,
    SeatPlanViewSet,
)
from orders.api.viewsets import OrderableItemViewSet, OrderItemViewSet, OrderStatusViewSet, OrderViewSet
from privacy.api.viewsets import ConsentKindViewSet, ConsentRecordViewSet, LegalPageViewSet
from qualifications.api.viewsets import (
    QualificationTypeViewSet,
    QualificationViewSet,
    SpecialTaskTypeViewSet,
    SpecialTaskViewSet,
)
from qualifications.api.viewsets.readiness import ReadinessViewSet, SubmissionViewSet
from search.api.viewsets import SearchViewSet
from servicebook.api.viewsets import AttendanceReportViewSet, AttendanceViewSet, ServiceViewSet
from settings_manager.api import (
    EmailLayoutTemplateViewSet,
    EmailTemplateViewSet,
    LDAPDepartmentMappingViewSet,
    OIDCGroupMappingViewSet,
    SettingsViewSet,
)
from stocktaking.api.viewsets import StockCountViewSet
from training.api.viewsets import (
    LibraryBlockCategoryViewSet,
    LibraryBlockTagViewSet,
    LibraryBlockViewSet,
    TrainingBlockViewSet,
    TrainingSessionViewSet,
    TrainingTemplateBlockViewSet,
    TrainingTemplateViewSet,
)
from users.api.viewsets.admin_viewsets import AdminUserViewSet, AuthGroupViewSet, PermissionViewSet
from users.api.viewsets.list_preferences import ListPreferenceViewSet, SavedListViewViewSet
from users.api_views import UserViewSet

api = routers.DefaultRouter()
api.register(r"list-preferences", ListPreferenceViewSet, basename="list-preferences")
api.register(r"saved-list-views", SavedListViewViewSet, basename="saved-list-views")
api.register(r"users", UserViewSet)
api.register(r"admin/users", AdminUserViewSet, basename="admin-users")
api.register(r"admin/groups", AuthGroupViewSet, basename="admin-groups")
api.register(r"admin/permissions", PermissionViewSet, basename="admin-permissions")

# Global search over all data types (docs/architecture/global-search.md)
api.register(r"search", SearchViewSet, basename="search")

# Department management
api.register(r"departments", DepartmentViewSet, basename="departments")
api.register(r"admin/department-roles", UserDepartmentRoleViewSet, basename="department-roles")
api.register(r"admin/role-templates", RoleTemplateViewSet, basename="role-templates")
api.register(r"role-assignments", RoleAssignmentViewSet, basename="role-assignments")
api.register(r"permission-catalog", PermissionCatalogViewSet, basename="permission-catalog")
api.register(r"role-member-options", RoleMemberOptionsViewSet, basename="role-member-options")
api.register(r"sync-jobs", SyncJobViewSet, basename="sync-jobs")
api.register(r"sync-runs", SyncRunViewSet, basename="sync-runs")
api.register(r"sync-accounts", ExternalAccountViewSet, basename="sync-accounts")
api.register(r"members", MemberViewSet)
api.register(r"parents", ParentViewSet)
api.register(r"statuses", StatusViewSet)
api.register(r"member-fields", MemberFieldDefinitionViewSet, basename="member-fields")
api.register(r"groups", GroupViewSet)
api.register(r"group-policies", GroupPolicyViewSet, basename="group-policies")
api.register(r"member-card-fields", MemberCardFieldsViewSet, basename="member-card-fields")
api.register(r"member-lists", MemberListViewSet)
api.register(r"events", EventViewSet)
api.register(r"event-types", EventTypeViewSet)
api.register(r"attachments", AttachmentViewSet)
api.register(r"emails", EmailMessageViewSet)
api.register(r"membership/events", MembershipEventViewSet, basename="membership-events")
api.register(r"membership/annual-reports", AnnualReportViewSet, basename="membership-annual-reports")
api.register(r"membership/statistics-profiles", StatisticsProfileViewSet, basename="membership-statistics-profiles")
api.register(r"admissions/forms", AdmissionFormViewSet, basename="admission-forms")
api.register(r"admissions/text-blocks", AdmissionTextBlockViewSet, basename="admission-text-blocks")
api.register(r"admissions/vouchers", AdmissionVoucherViewSet, basename="admission-vouchers")
api.register(r"admissions/applications", ApplicationViewSet, basename="admission-applications")
api.register(r"admissions/meetings", CommitteeMeetingViewSet, basename="admission-meetings")
api.register(r"public/admissions", PublicAdmissionViewSet, basename="public-admissions")

api.register(r"document-templates", DocumentTemplateViewSet, basename="document-templates")


api.register(r"inventory/items", ItemViewSet)
api.register(r"inventory/categories", CategoryViewSet)
api.register(r"inventory/variants", ItemVariantViewSet)
api.register(r"inventory/locations", StorageLocationViewSet)
api.register(r"inventory/stocks", StockViewSet)
api.register(r"inventory/transactions", TransactionViewSet)
api.register(r"inventory/stock-counts", StockCountViewSet, basename="stock-count")
# Geräte & PSA (Einzelstücke mit Prüfpflicht; getrennt von der Kleiderkammer)
api.register(r"equipment/groups", EquipmentGroupViewSet, basename="equipment-group")
api.register(r"equipment/assets", AssetViewSet, basename="equipment-asset")
api.register(r"equipment/due", DueViewSet, basename="equipment-due")
api.register(r"equipment/reports", InspectionReportViewSet, basename="equipment-report")
api.register(r"equipment/inspection-types", InspectionTypeViewSet, basename="equipment-inspection-type")
api.register(r"equipment/inspections", InspectionViewSet, basename="equipment-inspection")
api.register(r"equipment/rooms", StorageRoomViewSet, basename="equipment-room")
api.register(r"equipment/articles", ArticleViewSet, basename="equipment-article")
api.register(r"equipment/sets", SetViewSet, basename="equipment-set")
api.register(r"equipment/workshops", WorkshopViewSet, basename="equipment-workshop")
api.register(r"equipment/work-orders", WorkOrderViewSet, basename="equipment-work-order")
api.register(r"equipment/fills", CylinderFillViewSet, basename="equipment-fill")
api.register(r"equipment/vehicle-log", VehicleLogViewSet, basename="equipment-vehicle-log")
api.register(r"catalogs/values", ValueListViewSet, basename="catalog-values")
api.register(r"operations/briefings", BriefingViewSet, basename="briefing")
api.register(r"operations/report-templates", ReportTemplateViewSet, basename="report-template")
api.register(r"operations/text-blocks", ReportTextBlockViewSet, basename="report-text-block")
api.register(r"operations/seat-plans", SeatPlanViewSet, basename="seat-plan")
api.register(r"operations", OperationViewSet, basename="operation")
api.register(r"accidents", AccidentViewSet, basename="accident")
api.register(r"awards/rules", RuleViewSet, basename="award-rule")
api.register(r"awards/proposals", ProposalViewSet, basename="award-proposal")
api.register(r"contacts/places", PlaceViewSet, basename="contact-place")
api.register(r"contacts", ContactViewSet, basename="contact")


api.register(r"servicebook/services", ServiceViewSet)
api.register(r"servicebook/attendances", AttendanceViewSet)
api.register(r"servicebook/attendance-report", AttendanceReportViewSet, basename="attendance-report")

# Orders endpoints
api.register(r"orders", OrderViewSet)
api.register(r"order-items", OrderItemViewSet)
api.register(r"orderable-items", OrderableItemViewSet)
api.register(r"order-statuses", OrderStatusViewSet)

# Qualifications endpoints - register most specific routes FIRST to avoid conflicts
# More specific routes must come before generic ones or they won't match
api.register(r"qualifications/types", QualificationTypeViewSet, basename="qualification-types")
api.register(r"qualifications/specialtask-types", SpecialTaskTypeViewSet, basename="qualification-specialtask-types")
api.register(r"qualifications/specialtasks", SpecialTaskViewSet, basename="qualification-specialtasks")
api.register(r"qualifications/submissions", SubmissionViewSet, basename="evidence-submissions")
api.register(r"readiness", ReadinessViewSet, basename="readiness")
api.register(r"qualifications", QualificationViewSet, basename="qualifications")

# Settings endpoints
api.register(r"settings", SettingsViewSet, basename="settings")
api.register(r"settings/email-templates", EmailTemplateViewSet, basename="email-templates")
api.register(r"settings/email-layout-templates", EmailLayoutTemplateViewSet, basename="email-layout-templates")
api.register(r"ldap-department-mappings", LDAPDepartmentMappingViewSet, basename="ldap-department-mappings")
api.register(r"oidc-group-mappings", OIDCGroupMappingViewSet, basename="oidc-group-mappings")

# Privacy (DSGVO): legal texts and consent records
api.register(r"privacy/legal-pages", LegalPageViewSet, basename="privacy-legal-pages")
api.register(r"privacy/consents", ConsentRecordViewSet, basename="privacy-consents")
api.register(r"privacy/consent-kinds", ConsentKindViewSet, basename="privacy-consent-kinds")

# Training endpoints - most specific routes FIRST
api.register(r"training/library/categories", LibraryBlockCategoryViewSet, basename="training-library-categories")
api.register(r"training/library/tags", LibraryBlockTagViewSet, basename="training-library-tags")
api.register(r"training/library", LibraryBlockViewSet, basename="training-library")
api.register(r"training/sessions", TrainingSessionViewSet, basename="training-sessions")
api.register(r"training/blocks", TrainingBlockViewSet, basename="training-blocks")
api.register(r"training/templates", TrainingTemplateViewSet, basename="training-templates")
api.register(r"training/template-blocks", TrainingTemplateBlockViewSet, basename="training-template-blocks")
