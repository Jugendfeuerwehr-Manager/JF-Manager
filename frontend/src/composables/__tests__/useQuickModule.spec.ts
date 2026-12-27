vi.mock('@/api', () => ({ default: { get: vi.fn() } }))
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { useQuickModule } from '../useQuickModule'

const { auth, rights } = vi.hoisted(() => {
  const rights = new Set<string>()
  return {
    rights,
    auth: {
      user: { quick_module: '' }, isOrgWide: false, linkedPerson: { member: false, children: false },
      hasPerm: (permission: string) => rights.has(permission), updateProfile: vi.fn(),
    },
  }
})
vi.mock('@/stores/auth', () => ({ useAuthStore: () => auth }))
vi.mock('@/stores/duties', () => ({ useDutiesStore: () => ({ duties: [], openCount: 0 }) }))
vi.mock('vue-router', () => ({ useRoute: () => ({ path: '/' }) }))

function quick(...allowed: string[]) {
  rights.clear()
  allowed.forEach(right => rights.add(right))
  return useQuickModule().quickItem.value?.to
}

describe('module in the middle of the bottom bar', () => {
  beforeEach(() => { auth.user.quick_module = ''; auth.linkedPerson.member = false })

  it('suggests what the account works with', () => {
    expect(quick('view_member', 'members.change_member', 'inventory.change_item', 'view_item')).toBe('/members')
    // Gerätewart: looks after the material, not after the members.
    expect(quick('view_member', 'inventory.change_item', 'view_item')).toBe('/inventory')
    expect(quick('view_trainingsession')).toBe('/training')
    expect(quick()).toBeUndefined()
  })

  it('prefers work over the own area', () => {
    auth.linkedPerson.member = true
    expect(quick('view_service')).toBe('/servicebook')
    expect(quick()).toBe('/ich/dienste')
  })

  it('follows the choice of the account as long as it may open the module', () => {
    auth.user.quick_module = '/lists'
    expect(quick('view_member', 'view_memberlist')).toBe('/lists')
    expect(quick('view_member')).toBe('/members')
  })

  it('never offers what is in the bar anyway', () => {
    quick('view_member')
    expect(useQuickModule().choices.value.map(area => area.id)).toEqual(['members'])
  })
})
