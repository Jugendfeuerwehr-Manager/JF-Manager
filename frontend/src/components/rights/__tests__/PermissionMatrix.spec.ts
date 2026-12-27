import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import PermissionMatrix from '../molecules/PermissionMatrix.vue'
import { indexCatalog } from '@/utils/permissionMatrix'
import type { PermissionCatalog } from '@/types/permission-catalog'

const right = (name: string, action: 'view' | 'change' | 'delete' | 'extra', label: string, needs: string[] = [], sensitive = false) => ({
  name, action, label, allows: `${label} erlaubt`, not_allows: '', needs, sensitive,
})
const catalog: PermissionCatalog = {
  areas: [{
    key: 'members', label: 'Mitglieder', technical: false,
    objects: [{
      key: 'members.member', label: 'Mitglieder', what: 'Stammdaten',
      rights: [
        right('members.view_member', 'view', 'Ansehen'),
        right('members.change_member', 'change', 'Ändern', ['members.view_member']),
        right('members.delete_member', 'delete', 'Löschen', ['members.view_member']),
        right('members.export_member', 'extra', 'Exportieren', ['members.view_member'], true),
      ],
    }],
  }],
}

function render(selected: string[] = [], readonly = false) {
  return mount(PermissionMatrix, {
    props: { areas: catalog.areas, index: indexCatalog(catalog), selected, saved: selected, readonly, initiallyOpen: ['members'] },
    global: { plugins: [PrimeVue] },
  })
}

describe('PermissionMatrix', () => {
  const step = (wrapper: ReturnType<typeof render>, label: string) =>
    wrapper.findAll('.level-control button').find(button => button.text() === label)!

  it('sets a level with every right it includes', async () => {
    const wrapper = render()
    await step(wrapper, 'Bearbeiten').trigger('click')
    expect(wrapper.emitted('update:selected')?.[0]).toEqual([['members.change_member', 'members.view_member']])
    await step(wrapper, 'Alles').trigger('click')
    expect(wrapper.emitted('update:selected')?.[1]).toEqual([['members.change_member', 'members.delete_member', 'members.view_member']])
  })

  it('shows the current level and names a mixture as own selection', () => {
    expect(step(render(['members.view_member']), 'Ansehen').attributes('aria-pressed')).toBe('true')
    const mixed = render(['members.delete_member', 'members.view_member'])
    expect(mixed.find('.level-control [aria-pressed="true"]').exists()).toBe(false)
    expect(mixed.text()).toContain('Eigene Auswahl: Ansehen, Löschen')
  })

  it('offers special rights next to the object and marks sensitive ones in words', async () => {
    const wrapper = render(['members.view_member'])
    const extra = wrapper.findAll('button.chip').find(button => button.text().includes('Exportieren'))!
    expect(extra.text()).toContain('besonders geschützt')
    await extra.trigger('click')
    expect(wrapper.emitted('update:selected')?.[0]).toEqual([['members.export_member', 'members.view_member']])
  })

  it('explains the single rights on request', async () => {
    const wrapper = render()
    await wrapper.get('.details-toggle').trigger('click')
    expect(wrapper.get('.details').text()).toContain('Exportieren erlaubt')
    expect(wrapper.get('.details').text()).toContain('members.export_member')
  })

  it('does not offer changes when read-only', async () => {
    const wrapper = render(['members.view_member'], true)
    expect(wrapper.find('.level-control').exists()).toBe(false)
    expect(wrapper.text()).toContain('Ansehen')
    await wrapper.get('button.chip').trigger('click')
    expect(wrapper.emitted('update:selected')).toBeUndefined()
  })
})
