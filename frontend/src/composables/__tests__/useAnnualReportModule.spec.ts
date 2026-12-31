import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { useAnnualReportModule } from '../useAnnualReportModule'
import { useClientConfiguration } from '../useClientConfiguration'
import { useDepartmentsStore } from '@/stores/departments'

describe('annual report module', () => {
  const { configuration } = useClientConfiguration()
  beforeEach(() => {
    setActivePinia(createPinia())
    useDepartmentsStore().departments = [{ id: 1, org_kind: 'JF' }, { id: 2, org_kind: 'EA' }, { id: 3, org_kind: 'SO' }] as never
  })
  afterEach(() => { configuration.annual_report_enabled = true })

  it('asks only departments that report to the DJF', () => {
    const { appliesTo } = useAnnualReportModule()
    expect([1, 2, 3, null].map((id) => appliesTo(id))).toEqual([true, false, false, true])
  })

  it('asks nobody once the organisation switched it off', () => {
    configuration.annual_report_enabled = false
    const { appliesTo, enabled } = useAnnualReportModule()
    expect(enabled.value).toBe(false)
    expect(appliesTo(1)).toBe(false)
  })
})
