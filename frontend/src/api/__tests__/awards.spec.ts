import { describe, expect, it } from 'vitest'
import { describeRule, type AwardRule } from '../awards'

const base: AwardRule = {
  id: 1, kind: 'honour', kind_display: 'Ehrung', name: 'Ehrennadel', person_kind: 'PER', level: '', years_of_service: 10,
  service_from_age: 10, gender: '', previous_rank: '', years_in_rank: null, min_age: null, required_course: '', course_count: null,
  other_course: '', other_course_count: null, position: '', conditions: [], is_active: true, from_mpf: true,
}

describe('describeRule', () => {
  it('summarises honours with conditions', () => {
    const text = describeRule({ ...base, conditions: [{ type: 'exclude', category: 'Einheit', value: 'Spielmannszug' }] })
    expect(text).toBe('10 Dienstjahre · gezählt ab 10 Jahren · nicht Einheit Spielmannszug')
  })

  it('summarises promotions', () => {
    const text = describeRule({ ...base, kind: 'promotion', years_of_service: null, service_from_age: null, previous_rank: 'Anwärter', min_age: 18, course_count: 1, gender: 'female' })
    expect(text).toBe('aus Anwärter · ab 18 Jahren · 1 Lehrgang/Lehrgänge · weiblich')
  })
})
