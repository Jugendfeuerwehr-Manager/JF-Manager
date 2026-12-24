import { computed } from 'vue'
import { moduleEnabled } from '@/composables/useClientConfiguration'
import { useAuthStore } from '@/stores/auth'

/** Whether to offer "Unfall melden" at an operation or a training session; the server checks the department. */
export function useAccidentReporting() {
  const auth = useAuthStore()
  return { mayReportAccident: computed(() => moduleEnabled('accidents') && auth.hasPerm('accidents.add_accidentreport')) }
}
