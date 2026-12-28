import { describe, expect, it, vi } from 'vitest'
import type { MemberColumn } from '@/types/memberTable'
import { cardColumns } from '../useMemberCard'

vi.mock('vue-router', () => ({ useRoute: () => ({ query: {} }), useRouter: () => ({}) }))

const column = (key: string): MemberColumn => ({ key, label: key, group: 'Person', icon: '' })
const available = ['age', 'group', 'status', 'mobile', 'qualification.3'].map(column)
const pick = (...keys: string[]) => keys.map(column)
const keys = (fields: string[], chosen: MemberColumn[]) => cardColumns(available, fields, chosen).map((entry) => entry.key)

describe('cardColumns', () => {
  it('shows only the fields of the department while the standard columns are untouched', () => {
    expect(keys(['mobile'], pick('age', 'group', 'status'))).toEqual(['mobile'])
  })

  it('adds own columns below without repeating a field or the fixed status', () => {
    expect(keys(['age', 'mobile'], pick('status', 'qualification.3', 'age'))).toEqual(['age', 'mobile', 'qualification.3'])
  })

  it('leaves out fields the account may not see and shows the age instead of the birthday', () => {
    expect(keys(['birthday', 'email'], pick('age', 'group', 'status'))).toEqual(['age'])
  })
})
