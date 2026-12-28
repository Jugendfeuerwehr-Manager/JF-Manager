import { describe, expect, it } from 'vitest'
import type { WorkPackage } from '@/types/equipment'
import { byUrgency, isScheduled, suggestDay, urgency } from '../workPackages'

const today = '2026-12-24' // Thursday
const item = (over: Partial<WorkPackage>): WorkPackage => ({
  key: 'a', workshop: { id: 1, name: 'Atemschutz' }, source: 'due', title: 'Halbjahr', article: 'Maske', planned_for: null, due_date: null, inspection_code: 'HJ', orders: [], ...over,
})

describe('work packages', () => {
  it('treats the deadline as "not planned yet"', () => {
    expect(isScheduled(item({ planned_for: '2027-01-10', due_date: '2027-01-10' }))).toBe(false)
    expect(isScheduled(item({ planned_for: '2027-01-05', due_date: '2027-01-10' }))).toBe(true)
  })

  it('puts blocked and overdue packages first', () => {
    const planned = item({ key: 'p', planned_for: '2027-01-05', due_date: '2027-01-10' })
    const overdue = item({ key: 'o', due_date: '2026-12-20' })
    const defect = item({ key: 'd', source: 'defect' })
    expect(byUrgency([planned, overdue, defect], today).map((entry) => entry.key)).toEqual(['o', 'd', 'p'])
    expect(urgency(item({ planned_for: '2027-01-12', due_date: '2027-01-10' }), today).late).toBe(true)
  })

  it('suggests a day on which the workshop already works, before the deadline', () => {
    const open = item({ due_date: '2027-01-20' })
    const other = item({ key: 'b', planned_for: '2027-01-12', due_date: '2027-02-01' })
    const foreign = item({ key: 'c', workshop: { id: 2, name: 'Kfz' }, planned_for: '2026-12-29' })
    expect(suggestDay(open, [open, other, foreign], today)).toBe('2027-01-12')
  })

  it('otherwise suggests a weekday a week before, never in the past', () => {
    expect(suggestDay(item({ due_date: '2027-01-17' }), [], today)).toBe('2027-01-11') // the 10th is a Sunday
    expect(suggestDay(item({ due_date: '2026-12-01' }), [], today)).toBe('2026-12-28') // after Christmas and the weekend
    expect(suggestDay(item({ due_date: '2027-04-05' }), [], '2027-03-25')).toBe('2027-03-30') // Easter Monday is the 29th
  })
})
