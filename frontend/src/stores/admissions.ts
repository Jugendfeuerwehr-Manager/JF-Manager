import { defineStore } from 'pinia'
import { ref } from 'vue'
import { admissionVouchersApi, applicationsApi, meetingsApi } from '@/api/admissions'
import type {
  AdmissionVoucher,
  ApplicationDeletionImpact,
  ApplicationDetail,
  ApplicationListItem,
  ApplicationStatus,
  ApplicationVerification,
  CommitteeMeeting,
  CommitteeMeetingInput,
  CreatedVoucher,
  DecisionInput,
  MeetingDeletionImpact,
  ParentSuggestion,
  TakeOverInput,
  VoucherCreate
} from '@/types/admissions'
import { getApiErrorMessage } from '@/utils/apiError'
import { cachedLoader } from '@/utils/responseCache'

export const useAdmissionsStore = defineStore('admissions', () => {
  const applications = ref<ApplicationListItem[]>([])
  const current = ref<ApplicationDetail | null>(null)
  const verification = ref<ApplicationVerification | null>(null)
  const parentSuggestions = ref<ParentSuggestion[][]>([])
  const vouchers = ref<AdmissionVoucher[]>([])
  const meetings = ref<CommitteeMeeting[]>([])
  const loading = ref(false)
  const saving = ref(false)
  const error = ref<string | null>(null)

  async function run<T>(task: () => Promise<T>, message: string, flag = loading): Promise<T> {
    flag.value = true
    error.value = null
    try {
      return await task()
    } catch (e) {
      error.value = getApiErrorMessage(e, message)
      throw e
    } finally {
      flag.value = false
    }
  }

  const loadApplications = cachedLoader({
    name: 'applications',
    request: (params?: { status?: ApplicationStatus; search?: string }) => applicationsApi.list({ ...params, limit: 200 }),
    apply: (data) => { applications.value = data.results },
    loading,
    error,
    message: 'Anträge konnten nicht geladen werden',
  })

  async function fetchApplications(params?: { status?: ApplicationStatus; search?: string }) {
    await loadApplications(params).catch(() => undefined)
  }

  async function openApplication(id: number) {
    await run(async () => {
      const [detail, check, suggestions] = await Promise.all([
        applicationsApi.get(id),
        applicationsApi.verify(id),
        applicationsApi.parentSuggestions(id)
      ])
      current.value = detail.data
      verification.value = check.data
      parentSuggestions.value = suggestions.data
    }, 'Antrag konnte nicht geladen werden').catch(() => undefined)
  }

  async function decide(id: number, data: DecisionInput) {
    return run(async () => {
      current.value = (await applicationsApi.decide(id, data)).data
      verification.value = (await applicationsApi.verify(id)).data
      return current.value
    }, 'Beschluss konnte nicht gespeichert werden', saving)
  }

  async function takeOver(id: number, data: TakeOverInput) {
    return run(async () => {
      const result = (await applicationsApi.takeOver(id, data)).data
      current.value = (await applicationsApi.get(id)).data
      return result.member
    }, 'Antrag konnte nicht übernommen werden', saving)
  }

  async function exportSealed(id: number) {
    return run(async () => {
      const data = (await applicationsApi.exportSealed(id)).data
      verification.value = (await applicationsApi.verify(id)).data
      return data
    }, 'Export fehlgeschlagen', saving)
  }

  async function fetchApplicationDeletionImpact(id: number): Promise<ApplicationDeletionImpact> {
    return run(
      async () => (await applicationsApi.deletionImpact(id)).data,
      'Auswirkungen des Löschens konnten nicht geladen werden',
      saving
    )
  }

  /** Deletes the application with its files and decisions; its seals stay. */
  async function deleteApplication(id: number) {
    return run(async () => {
      await applicationsApi.remove(id)
      applications.value = applications.value.filter((application) => application.id !== id)
      if (current.value?.id === id) {
        current.value = null
        verification.value = null
      }
    }, 'Antrag konnte nicht gelöscht werden', saving)
  }

  const loadVouchers = cachedLoader({
    name: 'admissionVouchers',
    request: (form?: number) => admissionVouchersApi.list({ form, limit: 200 }),
    apply: (data) => { vouchers.value = data.results },
    loading,
    error,
    message: 'Voucher konnten nicht geladen werden',
  })

  async function fetchVouchers(form?: number) {
    await loadVouchers(form).catch(() => undefined)
  }

  async function createVoucher(data: VoucherCreate): Promise<CreatedVoucher> {
    return run(async () => {
      const created = (await admissionVouchersApi.create(data)).data
      vouchers.value = [created, ...vouchers.value]
      return created
    }, 'Voucher konnte nicht erstellt werden', saving)
  }

  async function revokeVoucher(id: number) {
    return run(async () => {
      const revoked = (await admissionVouchersApi.revoke(id)).data
      vouchers.value = vouchers.value.map((voucher) => (voucher.id === id ? revoked : voucher))
    }, 'Voucher konnte nicht widerrufen werden', saving)
  }

  const loadMeetings = cachedLoader({
    name: 'admissionMeetings',
    request: () => meetingsApi.list({ limit: 200 }),
    apply: (data) => { meetings.value = data.results },
    loading,
    error,
    message: 'Sitzungen konnten nicht geladen werden',
  })

  async function fetchMeetings() {
    await loadMeetings().catch(() => undefined)
  }

  async function createMeeting(data: CommitteeMeetingInput) {
    return run(async () => {
      const meeting = (await meetingsApi.create(data)).data
      meetings.value = [meeting, ...meetings.value]
      return meeting
    }, 'Sitzung konnte nicht angelegt werden', saving)
  }

  async function updateMeeting(id: number, data: Partial<CommitteeMeetingInput>) {
    return run(async () => {
      const meeting = (await meetingsApi.update(id, data)).data
      meetings.value = meetings.value.map((item) => (item.id === id ? meeting : item))
      return meeting
    }, 'Sitzung konnte nicht gespeichert werden', saving)
  }

  async function fetchMeetingDeletionImpact(id: number): Promise<MeetingDeletionImpact> {
    return run(
      async () => (await meetingsApi.deletionImpact(id)).data,
      'Auswirkungen des Löschens konnten nicht geladen werden',
      saving
    )
  }

  /** Deletes the meeting; its decisions are lifted and the applications are open again. */
  async function deleteMeeting(id: number) {
    return run(async () => {
      await meetingsApi.remove(id)
      meetings.value = meetings.value.filter((meeting) => meeting.id !== id)
      applications.value = (await applicationsApi.list({ limit: 200 })).data.results
    }, 'Sitzung konnte nicht gelöscht werden', saving)
  }

  async function decideInMeeting(id: number, data: DecisionInput & { applications: number[] }) {
    return run(async () => {
      await meetingsApi.decide(id, data)
      meetings.value = (await meetingsApi.list({ limit: 200 })).data.results
      applications.value = (await applicationsApi.list({ limit: 200 })).data.results
    }, 'Beschlüsse konnten nicht gespeichert werden', saving)
  }

  return {
    applications,
    current,
    verification,
    parentSuggestions,
    vouchers,
    meetings,
    loading,
    saving,
    error,
    fetchApplications,
    openApplication,
    decide,
    takeOver,
    exportSealed,
    fetchApplicationDeletionImpact,
    deleteApplication,
    fetchVouchers,
    createVoucher,
    revokeVoucher,
    fetchMeetings,
    createMeeting,
    updateMeeting,
    fetchMeetingDeletionImpact,
    deleteMeeting,
    decideInMeeting
  }
})
