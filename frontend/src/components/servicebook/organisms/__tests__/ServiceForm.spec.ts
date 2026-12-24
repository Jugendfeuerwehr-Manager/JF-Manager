import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, shallowMount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ServiceForm from '../ServiceForm.vue'
import { useUsersStore } from '@/stores/users'
import { useDepartmentsStore } from '@/stores/departments'
import { useAuthStore } from '@/stores/auth'

vi.mock('@/api/settings', () => ({ settingsApi: { getService: vi.fn().mockResolvedValue({ data: {}, headers: {} }) } }))

describe('service lead picker', () => {
  it('offers active accounts and keeps an already assigned, now inactive lead by name', async () => {
    setActivePinia(createPinia())
    const users = useUsersStore()
    const fetchUsers = vi.spyOn(users, 'fetchUsers').mockImplementation(async () => {
      users.users = [{ id: 1, username: 'aktiv', full_name: 'Alex Aktiv' }] as never
      return users.users
    })
    const wrapper = shallowMount(ServiceForm, {
      props: { initialData: { operations_manager: [{ id: 9, username: 'alt', full_name: 'Robin Alt', email: '' }] } as never },
    })
    await flushPromises()
    expect(fetchUsers).toHaveBeenCalledWith({ limit: 1000, is_active: true })
    expect(wrapper.findComponent({ name: 'UserChipSelector' }).props('options')).toEqual([
      { label: 'Alex Aktiv', value: 1 },
      { label: 'Robin Alt (inaktiv)', value: 9 },
    ])
  })
})

describe('hidden services (issue #57)', () => {
  it('sends the audience with the create call, because the exercise is published at once', async () => {
    localStorage.clear()
    setActivePinia(createPinia())
    vi.spyOn(useUsersStore(), 'fetchUsers').mockResolvedValue([] as never)
    vi.spyOn(useAuthStore(), 'hasPerm').mockReturnValue(true)
    const store = useDepartmentsStore()
    store.departments = [{ id: 1, name: 'Mitte' }] as never
    store.setActiveDepartment(1)
    const wrapper = shallowMount(ServiceForm)
    await flushPromises()
    const vm = wrapper.vm as unknown as { formData: { start: Date, end: Date, topic: string }, createTrainingSession: boolean, audience: unknown }
    Object.assign(vm.formData, { start: new Date('2026-11-01T18:00:00Z'), end: new Date('2026-11-01T19:00:00Z'), topic: 'Besprechung' })
    vm.audience = { circles: [5], users: [], restricted: true }
    await wrapper.find('form').trigger('submit')
    expect(wrapper.emitted('submit')![0]![0]).not.toHaveProperty('restricted')
    vm.createTrainingSession = true
    await wrapper.find('form').trigger('submit')
    expect(wrapper.emitted('submit')![1]![0]).toMatchObject({ create_training_session: true, restricted: true, staff_circles: [5] })
  })
})

describe('service department', () => {
  const departments = [{ id: 1, name: 'Süd-Ost' }, { id: 2, name: 'Mitte' }] as never
  const service = { start: '2026-11-01T18:00:00Z', end: '2026-11-01T20:00:00Z', operations_manager: [] }

  beforeEach(() => {
    localStorage.clear()
    setActivePinia(createPinia())
    vi.spyOn(useUsersStore(), 'fetchUsers').mockResolvedValue([] as never)
  })

  const departmentSelect = (wrapper: ReturnType<typeof shallowMount>) => wrapper.findComponent({ name: 'Select' })
  const optionsOf = (wrapper: ReturnType<typeof shallowMount>) =>
    (wrapper.vm as unknown as { departmentOptions: { id: number | string; name: string }[] }).departmentOptions

  it('is not asked when a department is active', async () => {
    const store = useDepartmentsStore()
    store.departments = departments
    store.setActiveDepartment(1)
    const wrapper = shallowMount(ServiceForm)
    await flushPromises()
    expect(departmentSelect(wrapper).exists()).toBe(false)
  })

  it('is required in the all-departments view and sent with the service', async () => {
    useDepartmentsStore().departments = departments
    const wrapper = shallowMount(ServiceForm, { props: { initialData: null } })
    await flushPromises()
    ;(wrapper.vm as unknown as { formData: { start: Date; end: Date } }).formData.start = new Date(service.start)
    ;(wrapper.vm as unknown as { formData: { start: Date; end: Date } }).formData.end = new Date(service.end)
    await wrapper.find('form').trigger('submit')
    expect(wrapper.emitted('submit')).toBeUndefined()
    expect(wrapper.text()).toContain('Bitte eine Abteilung wählen')

    departmentSelect(wrapper).vm.$emit('update:modelValue', 2)
    await wrapper.find('form').trigger('submit')
    expect(wrapper.emitted('submit')?.[0]?.[0]).toMatchObject({ department: 2 })
  })

  it('lets organisation-wide accounts create a service for all departments', async () => {
    useDepartmentsStore().departments = departments
    useAuthStore().user = { has_org_wide_access: true, department_roles: [] } as never
    const wrapper = shallowMount(ServiceForm, { props: { initialData: null } })
    await flushPromises()
    expect(optionsOf(wrapper)[0]).toEqual({ id: 'organisation', name: 'Alle Abteilungen (gemeinsamer Dienst)' })
    ;(wrapper.vm as unknown as { formData: { start: Date; end: Date } }).formData.start = new Date(service.start)
    ;(wrapper.vm as unknown as { formData: { start: Date; end: Date } }).formData.end = new Date(service.end)
    departmentSelect(wrapper).vm.$emit('update:modelValue', 'organisation')
    await wrapper.find('form').trigger('submit')
    expect(wrapper.emitted('submit')?.[0]?.[0]).toMatchObject({ department: null })
  })

  it('does not offer the organisation-wide choice to department roles', async () => {
    useDepartmentsStore().departments = departments
    const wrapper = shallowMount(ServiceForm, { props: { initialData: null } })
    await flushPromises()
    expect(optionsOf(wrapper).map((o) => o.id)).toEqual([1, 2])
  })

  it('lets a service without department be assigned to one', async () => {
    const store = useDepartmentsStore()
    store.departments = departments
    store.setActiveDepartment(1)
    const wrapper = shallowMount(ServiceForm, { props: { initialData: { ...service, department: null } as never } })
    await flushPromises()
    expect(departmentSelect(wrapper).exists()).toBe(true)
  })
})

describe('training calendar checkbox', () => {
  type Vm = { formData: { start: Date; end: Date; topic: string }; createTrainingSession: boolean }

  beforeEach(() => {
    localStorage.clear()
    setActivePinia(createPinia())
    vi.spyOn(useUsersStore(), 'fetchUsers').mockResolvedValue([] as never)
    const store = useDepartmentsStore()
    store.departments = [{ id: 1, name: 'Süd-Ost' }] as never
    store.setActiveDepartment(1)
  })

  const mountWith = async (permissions: string[], initialData: unknown = null) => {
    useAuthStore().user = { qualified_permissions: permissions, department_roles: [] } as never
    const wrapper = shallowMount(ServiceForm, { props: { initialData: initialData as never } })
    await flushPromises()
    return wrapper
  }

  const fill = (wrapper: ReturnType<typeof shallowMount>, end = '2026-12-01T19:00:00') => {
    const vm = wrapper.vm as unknown as Vm
    vm.formData.start = new Date('2026-12-01T17:00:00')
    vm.formData.end = new Date(end)
    vm.formData.topic = 'Knoten'
    vm.createTrainingSession = true
  }

  it('is only offered to planners when creating a service', async () => {
    expect((await mountWith([])).findComponent({ name: 'Checkbox' }).exists()).toBe(false)
    expect((await mountWith(['training.can_manage_training'])).findComponent({ name: 'Checkbox' }).exists()).toBe(true)
    const editing = await mountWith(['training.can_manage_training'], { start: '2026-12-01T17:00:00Z', end: '2026-12-01T19:00:00Z', department: 1, operations_manager: [] })
    expect(editing.findComponent({ name: 'Checkbox' }).exists()).toBe(false)
  })

  it('sends the request to create the exercise', async () => {
    const wrapper = await mountWith(['training.can_manage_training'])
    fill(wrapper)
    await wrapper.find('form').trigger('submit')
    expect(wrapper.emitted('submit')?.[0]?.[0]).toMatchObject({ create_training_session: true, topic: 'Knoten' })
  })

  it('rejects services across several days', async () => {
    const wrapper = await mountWith(['training.can_manage_training'])
    fill(wrapper, '2026-12-02T09:00:00')
    await wrapper.find('form').trigger('submit')
    expect(wrapper.emitted('submit')).toBeUndefined()
    expect(wrapper.text()).toContain('am selben Tag enden')
  })
})
