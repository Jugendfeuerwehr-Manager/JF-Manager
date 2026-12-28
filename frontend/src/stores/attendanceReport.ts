import { defineStore } from 'pinia'
import { ref } from 'vue'
import { brandingApi } from '@/api/branding'
import { servicesApi } from '@/api/servicebook'
import type { PublicBranding } from '@/types/settings'
import type { AttendanceReport, AttendanceReportParams } from '@/types/servicebook'
import { classifyApiError, getApiErrorMessage, readBlobError, type ApiErrorKind } from '@/utils/apiError'
import { downloadBlob } from '@/utils/downloadBlob'
import { previousYear } from '@/utils/reportPeriod'

export const useAttendanceReportStore = defineStore('attendanceReport', () => {
  const report = ref<AttendanceReport | null>(null)
  /** What the evaluation on screen was asked for. */
  const params = ref<AttendanceReportParams | null>(null)
  /** The same evaluation one year earlier. */
  const previous = ref<AttendanceReport | null>(null)
  const loading = ref(false)
  const errorKind = ref<ApiErrorKind | null>(null)
  const error = ref<string | null>(null)
  const exporting = ref(false)
  const exportError = ref<string | null>(null)
  const branding = ref<PublicBranding | null>(null)
  let requestId = 0

  async function load(wanted: AttendanceReportParams, compare: boolean) {
    const id = ++requestId
    loading.value = true
    errorKind.value = null
    error.value = null
    try {
      const [current, before] = await Promise.all([
        servicesApi.getAttendanceReport(wanted),
        // The comparison is an extra: without it the evaluation still stands.
        compare
          ? servicesApi.getAttendanceReport({ ...wanted, ...previousYear(wanted) }).catch(() => null)
          : null,
      ])
      // A later choice wins over a slower earlier answer.
      if (id !== requestId) return
      report.value = current.data
      params.value = wanted
      previous.value = before?.data ?? null
    } catch (e) {
      if (id !== requestId) return
      report.value = null
      previous.value = null
      errorKind.value = classifyApiError(e)
      error.value = getApiErrorMessage(e, 'Bitte später erneut versuchen.')
    } finally {
      if (id === requestId) loading.value = false
    }
  }

  /** The file holds exactly what is on screen. */
  async function exportExcel() {
    if (!params.value) return
    const wanted = params.value
    exporting.value = true
    exportError.value = null
    try {
      const { data } = await servicesApi.exportAttendanceReport(wanted)
      downloadBlob(data, `Anwesenheit ${wanted.date_from} bis ${wanted.date_to}.xlsx`)
    } catch (e) {
      exportError.value = getApiErrorMessage(await readBlobError(e), 'Excel-Datei konnte nicht erstellt werden')
    } finally {
      exporting.value = false
    }
  }

  /** Name and logo for the PDF; without them it still carries the colour of the app. */
  async function fetchBranding() {
    if (branding.value) return
    try {
      branding.value = (await brandingApi.getPublicBranding()).data
    } catch {
      branding.value = null
    }
  }

  function reset() {
    requestId += 1
    report.value = null
    params.value = null
    previous.value = null
    loading.value = false
    errorKind.value = null
    error.value = null
    exportError.value = null
  }

  return {
    report, params, previous, loading, errorKind, error, exporting, exportError, branding,
    load, exportExcel, fetchBranding, reset,
  }
})
