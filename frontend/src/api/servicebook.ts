/**
 * Servicebook API Client
 *
 * HTTP client for servicebook endpoints (services and attendance)
 */

import apiClient from './index'
import type {
  AttendanceBoard,
  AttendanceState,
  AttendanceReport,
  AttendanceReportParams,
  Service,
  ServiceDetail,
  ServiceFormData,
  ServiceListParams,
  AttendanceChartData,
  ServiceAttendanceSummaryResponse,
  Attendance,
  AttendanceCreate,
  AttendanceListParams,
  BulkAttendanceUpdate,
  BulkAttendanceUpdateResult,
  MemberAttendanceParams,
  MemberAttendanceResponse,
  PaginatedResponse,
  ServiceRegistrations,
  ApplyExcusedPreview,
  ApplyExcusedStaff,
  ServiceOverview,
} from '@/types/servicebook'

/**
 * Services API
 */
export const servicesApi = {
  getAttendanceBoard(id: number) {
    return apiClient.get<AttendanceBoard>(`/servicebook/services/${id}/attendance_board/`)
  },
  updateAttendanceBoard(
    id: number,
    data: {
      kind: 'member' | 'staff'
      person_id: number
      state: AttendanceState | null
      expected_state: AttendanceState | null
      /** PORTAL-04.4: move a linked person's entry from the other list. */
      replace_linked?: boolean
    },
  ) {
    return apiClient.patch<{ state: AttendanceState | null }>(
      `/servicebook/services/${id}/attendance_board/`,
      data,
    )
  },
  /** PART-02: registrations of the linked planned service next to attendance. */
  getRegistrations(id: number) {
    return apiClient.get<ServiceRegistrations>(`/servicebook/services/${id}/registrations/`)
  },
  /** PART-02: preview (dry_run) or apply cancellations as excused; never overwrites recorded values. */
  applyExcused(id: number, data: { dry_run: boolean; member_ids?: number[] }) {
    return apiClient.post<ApplyExcusedPreview>(
      `/servicebook/services/${id}/registrations/apply-excused/`,
      data,
    )
  },
  applyExcusedStaff(id: number, dryRun: boolean) {
    return apiClient.post<ApplyExcusedStaff>(
      `/servicebook/services/${id}/registrations/apply-excused/`,
      { kind: 'staff', dry_run: dryRun },
    )
  },
  /** PART-02: mobile list buckets (today, upcoming, attendance open). */
  getOverview(params?: { department?: number | null }) {
    return apiClient.get<ServiceOverview>('/servicebook/services/overview/', {
      params: params?.department ? { department: params.department } : undefined,
    })
  },
  /**
   * Attendance evaluation for members and team within a period
   */
  getAttendanceReport(params: AttendanceReportParams) {
    return apiClient.get<AttendanceReport>('/servicebook/attendance-report/', { params })
  },
  exportAttendanceReport(params: AttendanceReportParams) {
    return apiClient.get<Blob>('/servicebook/attendance-report/export-excel/', { params, responseType: 'blob' })
  },
  /**
   * List services with optional filtering and pagination
   */
  list(params?: ServiceListParams) {
    return apiClient.get<PaginatedResponse<Service>>('/servicebook/services/', { params })
  },

  /**
   * Get single service detail
   */
  get(id: number) {
    return apiClient.get<ServiceDetail>(`/servicebook/services/${id}/`)
  },

  /**
   * Create new service
   */
  create(data: ServiceFormData) {
    return apiClient.post<ServiceDetail>('/servicebook/services/', data)
  },

  /**
   * Update existing service (full update)
   */
  update(id: number, data: ServiceFormData) {
    return apiClient.put<ServiceDetail>(`/servicebook/services/${id}/`, data)
  },

  /**
   * Partially update service
   */
  partialUpdate(id: number, data: Partial<ServiceFormData>) {
    return apiClient.patch<ServiceDetail>(`/servicebook/services/${id}/`, data)
  },

  /**
   * Delete service
   */
  delete(id: number) {
    return apiClient.delete(`/servicebook/services/${id}/`)
  },

  /**
   * Get attendance chart data for visualization
   */
  getAttendanceChart() {
    return apiClient.get<AttendanceChartData>('/servicebook/services/attendance_chart/')
  },

  /**
   * Get attendance summary for a specific service
   */
  getAttendanceSummary(id: number) {
    return apiClient.get<ServiceAttendanceSummaryResponse>(
      `/servicebook/services/${id}/attendance_summary/`,
    )
  },
}

/**
 * Attendance API
 */
export const attendanceApi = {
  /**
   * List attendance records with optional filtering
   */
  list(params?: AttendanceListParams) {
    return apiClient.get<PaginatedResponse<Attendance>>('/servicebook/attendances/', { params })
  },

  /**
   * Get single attendance record
   */
  get(id: number) {
    return apiClient.get<Attendance>(`/servicebook/attendances/${id}/`)
  },

  /**
   * Create new attendance record
   */
  create(data: AttendanceCreate) {
    return apiClient.post<Attendance>('/servicebook/attendances/', data)
  },

  /**
   * Update attendance record (full update)
   */
  update(id: number, data: AttendanceCreate) {
    return apiClient.put<Attendance>(`/servicebook/attendances/${id}/`, data)
  },

  /**
   * Partially update attendance record
   */
  partialUpdate(id: number, data: Partial<AttendanceCreate>) {
    return apiClient.patch<Attendance>(`/servicebook/attendances/${id}/`, data)
  },

  /**
   * Delete attendance record
   */
  delete(id: number) {
    return apiClient.delete(`/servicebook/attendances/${id}/`)
  },

  /**
   * Bulk update or create attendance records for a service
   * This is the most efficient way to mark attendance for multiple members
   */
  bulkUpdate(data: BulkAttendanceUpdate) {
    return apiClient.post<BulkAttendanceUpdateResult>('/servicebook/attendances/bulk_update/', data)
  },

  /**
   * Get attendance records for a specific member
   */
  getByMember(params: MemberAttendanceParams) {
    return apiClient.get<MemberAttendanceResponse>('/servicebook/attendances/by_member/', {
      params,
    })
  },
}

/**
 * Combined servicebook API export
 */
export const servicebookApi = {
  services: servicesApi,
  attendance: attendanceApi,
}

export default servicebookApi
