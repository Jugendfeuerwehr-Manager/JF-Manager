import { expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { createPinia, setActivePinia } from 'pinia'
import QualificationsTable from '../QualificationsTable.vue'
import { useMembersStore } from '@/stores/members'
import { useQualificationsStore } from '@/stores/qualifications'
import { useUsersStore } from '@/stores/users'

it('lists the evidence for roles that may read neither members nor users', async () => {
  setActivePinia(createPinia())
  const store = useQualificationsStore()
  vi.spyOn(store, 'fetchQualificationTypes').mockResolvedValue([])
  vi.spyOn(useMembersStore(), 'fetchMembers').mockRejectedValue(new Error('403'))
  vi.spyOn(useUsersStore(), 'fetchUsers').mockRejectedValue(new Error('403'))
  const list = vi.spyOn(store, 'fetchQualifications').mockResolvedValue([])
  const wrapper = mount(QualificationsTable, { global: { plugins: [PrimeVue], stubs: { DataTable: true, Column: true, Select: true } } })
  await flushPromises()
  expect(list).toHaveBeenCalledOnce()
  expect(wrapper.find('label[for=member]').exists()).toBe(false)
  expect(wrapper.find('label[for=user]').exists()).toBe(false)
})
