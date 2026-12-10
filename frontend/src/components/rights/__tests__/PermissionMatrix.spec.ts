import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import PermissionMatrix from '../molecules/PermissionMatrix.vue'
import { indexCatalog } from '@/utils/permissionMatrix'
import type { PermissionCatalog } from '@/types/permission-catalog'

const right = (name: string, action: 'view' | 'change' | 'extra', label: string, needs: string[] = [], sensitive = false) => ({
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
  it('sets a right together with what it needs', async () => {
    const wrapper = render()
    await wrapper.find('button[aria-label="Mitglieder – Ändern"]').trigger('click')
    expect(wrapper.emitted('update:selected')?.[0]).toEqual([['members.change_member', 'members.view_member']])
    expect(wrapper.emitted('focus')?.[0]).toEqual(['members.change_member'])
  })

  it('offers special rights next to the object and marks sensitive objects', async () => {
    const wrapper = render(['members.view_member'])
    expect(wrapper.text()).toContain('sensibel')
    const extra = wrapper.findAll('button.pill').find(button => button.text().includes('Exportieren'))!
    await extra.trigger('click')
    expect(wrapper.emitted('update:selected')?.[0]).toEqual([['members.export_member', 'members.view_member']])
  })

  it('does not change anything when read-only', async () => {
    const wrapper = render([], true)
    await wrapper.find('button[aria-label="Mitglieder – Ansehen"]').trigger('click')
    expect(wrapper.emitted('update:selected')).toBeUndefined()
  })
})
