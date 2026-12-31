import { defineStore } from 'pinia'
import { ref } from 'vue'
import { brandingApi } from '@/api/branding'
import { annualReportApi } from '@/api/membership'
import { servicesApi } from '@/api/servicebook'
import type { AnnualReportResponse, ReportManual, StatisticsProfile } from '@/types/membership'
import type { Service, ServiceFormData } from '@/types/servicebook'
import { getApiErrorMessage, readBlobError } from '@/utils/apiError'
import { dataUrlToBlob } from '@/utils/dataUrl'
import { downloadBlob } from '@/utils/downloadBlob'
import { loadPdfImage } from '@/utils/pdfTheme'

export const useAnnualReportStore = defineStore('annualReport', () => {
  const report = ref<AnnualReportResponse | null>(null)
  const profile = ref<StatisticsProfile | null>(null)
  /** Services of the year that the report looks at. */
  const services = ref<Service[]>([])
  const servicesLoading = ref(false)
  const loading = ref(false)
  const saving = ref(false)
  const creatingSlides = ref(false)
  const error = ref<string | null>(null)

  async function load(department: number, year: number) {
    loading.value = true
    error.value = null
    try {
      const [preview, profiles] = await Promise.all([
        annualReportApi.preview(department, year),
        annualReportApi.profiles(department)
      ])
      report.value = preview.data
      profile.value = profiles.data.results[0] ?? null
    } catch (e) {
      report.value = null
      error.value = getApiErrorMessage(e, 'Jahresmeldung konnte nicht berechnet werden')
    } finally {
      loading.value = false
    }
  }

  async function loadServices(department: number, year: number) {
    servicesLoading.value = true
    try {
      services.value = (await servicesApi.list({ department, report_year: year, ordering: 'start', limit: 1000 })).data.results
    } catch (e) {
      services.value = []
      error.value = getApiErrorMessage(e, 'Dienste konnten nicht geladen werden')
    } finally {
      servicesLoading.value = false
    }
  }

  /** Say how services count and fetch the numbers that follow from it. */
  async function assignServices(
    department: number, year: number, ids: number[], data: Pick<ServiceFormData, 'report_category' | 'report_topics'>
  ) {
    await act(async () => {
      for (const id of ids) {
        const { report_category, report_topics } = (await servicesApi.partialUpdate(id, data)).data
        services.value = services.value.map((service) => (service.id === id ? { ...service, report_category, report_topics } : service))
      }
      report.value = (await annualReportApi.preview(department, year)).data
    }, 'Zuordnung konnte nicht gespeichert werden')
  }

  async function act(task: () => Promise<void>, message: string) {
    saving.value = true
    error.value = null
    try {
      await task()
    } catch (e) {
      error.value = getApiErrorMessage(e, message)
      throw e
    } finally {
      saving.value = false
    }
  }

  async function saveManual(department: number, year: number, manual: ReportManual) {
    await act(async () => {
      report.value = { ...report.value, ...(await annualReportApi.saveManual(department, year, manual)).data }
    }, 'Angaben konnten nicht gespeichert werden')
  }

  async function finalize(department: number, year: number) {
    await act(async () => {
      report.value = (await annualReportApi.finalize(department, year)).data
    }, 'Jahresmeldung konnte nicht festgeschrieben werden')
  }

  async function saveProfile(department: number, data: Partial<Omit<StatisticsProfile, 'id' | 'department'>>) {
    await act(async () => {
      profile.value = profile.value
        ? (await annualReportApi.updateProfile(profile.value.id, data)).data
        : (
            await annualReportApi.createProfile({
              department,
              djf_org_id: '',
              org_kind: 'JF',
              founded_on: null,
              include_status_categories: ['trial', 'active'],
              ...data
            })
          ).data
    }, 'Angaben zur Organisation konnten nicht gespeichert werden')
  }

  async function downloadXlsx(department: number, year: number) {
    await act(async () => {
      const blob = (await annualReportApi.exportXlsx(department, year)).data
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = `jahresmeldung-${year}.xlsx`
      link.click()
      URL.revokeObjectURL(url)
    }, 'Export fehlgeschlagen')
  }

  /** The slides work without a logo too, so an unreachable one is no error. */
  async function organisationLogo(): Promise<Blob | null> {
    try {
      const { logo_url } = (await brandingApi.getPublicBranding()).data
      const image = logo_url ? await loadPdfImage(logo_url) : null
      return image ? dataUrlToBlob(image) : null
    } catch {
      return null
    }
  }

  /** Tells whether the file was created; otherwise `error` says why not. */
  async function downloadSlides(department: number, year: number): Promise<boolean> {
    creatingSlides.value = true
    error.value = null
    try {
      const { data } = await annualReportApi.createSlides(department, year, await organisationLogo())
      downloadBlob(data, `Jahresbericht ${year}.pptx`)
      return true
    } catch (e) {
      error.value = getApiErrorMessage(await readBlobError(e), 'Folien konnten nicht erstellt werden')
      return false
    } finally {
      creatingSlides.value = false
    }
  }

  return {
    report, profile, services, servicesLoading, loading, saving, creatingSlides, error,
    load, loadServices, assignServices, saveManual, finalize, saveProfile, downloadXlsx, downloadSlides
  }
})
