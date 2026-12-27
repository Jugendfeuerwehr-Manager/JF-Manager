import { describe, expect, it } from 'vitest'
import { initialsOf, rolesSummary } from '../personLabels'

describe('labels for people', () => {
  it('builds initials from the first and last name', () => {
    expect(initialsOf('Mia Sophie Hartmann')).toBe('MH')
    expect(initialsOf('admin')).toBe('AD')
    expect(initialsOf(' ')).toBe('?')
  })

  it('sums up roles place by place', () => {
    const role = (name: string, department_id: number | null, department = '') => ({ template_id: 1, name, department_id, department })
    expect(rolesSummary([role('Jugendwart', null), role('Betreuer', 1, 'Nord'), role('Gerätewart', 1, 'Nord')])).toBe('Jugendwart überall · Betreuer, Gerätewart in Nord')
  })
})
