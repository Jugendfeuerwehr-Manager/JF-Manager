import { reactive } from 'vue'
import apiClient from '@/api'

/** Optional modules an organisation can switch on or off in the settings (CFG-MOD). */
export type ModuleKey =
  | 'equipment' | 'operations' | 'briefings' | 'readiness' | 'accidents' | 'awards' | 'contacts' | 'mpf' | 'annual_report' | 'pdf_annotations'

// Safe organisation-wide defaults, with no credentials or personal data.
const configuration = reactive({
  member_label: 'Mitglieder', staff_label: 'Betreuende', service_label: 'Dienstbuch', training_label: 'Ausbildung',
  training_start_time: '18:00', training_end_time: '20:00', default_block_duration_minutes: 15,
})
// Shipped defaults until the server answers (the API enforces the real switch): preview modules are opt-in.
const modules = reactive<Record<ModuleKey, boolean>>({
  equipment: false, operations: false, briefings: false, readiness: false, accidents: false, awards: false, contacts: false, mpf: false,
  annual_report: true, pdf_annotations: false,
})
let pending: Promise<void> | null = null

async function refresh() {
  const { data } = await apiClient.get<Partial<typeof configuration> & { modules?: Partial<Record<ModuleKey, boolean>> }>('/settings/client-defaults/')
  for (const key of Object.keys(configuration) as (keyof typeof configuration)[]) {
    const value = data[key]
    if (typeof value === typeof configuration[key]) Object.assign(configuration, { [key]: value })
  }
  for (const key of Object.keys(modules) as ModuleKey[]) {
    const value = data.modules?.[key]
    if (typeof value === 'boolean') modules[key] = value
  }
}

/** Loads the configuration once per page load (router guard); later calls reuse the result. */
function ensureLoaded(): Promise<void> {
  pending ??= refresh().catch(() => { pending = null })
  return pending
}

export function moduleEnabled(key: ModuleKey | undefined): boolean {
  return !key || modules[key] !== false
}

export function useClientConfiguration() {
  return { configuration, modules, refresh, ensureLoaded, moduleEnabled }
}
