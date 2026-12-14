import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { ref } from 'vue'
import LocationFormDialog from '../LocationFormDialog.vue'
import type { StorageLocation } from '@/types/inventory'

const { store, auth, departments, toastAdd } = vi.hoisted(() => ({
  store: {
    locations: [] as StorageLocation[],
    shareDepartments: [
      { id: 1, name: 'Jugendfeuerwehr', code: 'jf', color: '' },
      { id: 2, name: 'Einsatzabteilung', code: 'ea', color: '' },
      { id: 3, name: 'Kinderfeuerwehr', code: 'kf', color: '' },
    ],
    fetchShareDepartments: vi.fn(),
    createLocation: vi.fn(),
    updateLocation: vi.fn(),
  },
  auth: { isOrgWide: false, user: { is_superuser: false } },
  departments: { activeDepartmentId: 1 as number | null, departments: [{ id: 1, name: 'Jugendfeuerwehr' }] },
  toastAdd: vi.fn(),
}))

vi.mock('@/stores/inventory', () => ({ useInventoryStore: () => store }))
vi.mock('@/stores/auth', () => ({ useAuthStore: () => auth }))
vi.mock('@/stores/departments', () => ({ useDepartmentsStore: () => departments }))
vi.mock('@/composables/useRoleMemberOptions', () => ({
  useRoleMemberOptions: () => ({ members: ref([{ id: 1 }]), error: ref(''), load: vi.fn(), memberOptions: ref([]) }),
}))
vi.mock('primevue/usetoast', () => ({ useToast: () => ({ add: toastAdd }) }))

const room: StorageLocation = {
  id: 10,
  name: 'Gerätehaus',
  parent: null,
  parent_name: null,
  is_member: false,
  member: null,
  department: 1,
  shared_with: [2],
  shared_with_names: ['Einsatzabteilung'],
  full_path: 'Gerätehaus',
}

function render(props: Record<string, unknown> = {}) {
  return mount(LocationFormDialog, {
    props: { modelValue: false, ...props },
    global: {
      stubs: {
        Dialog: { template: '<div><slot /><slot name="footer" /></div>' },
        Message: true,
        Divider: true,
        Checkbox: true,
        InputText: true,
        Dropdown: {
          props: ['modelValue', 'options', 'disabled'],
          emits: ['update:modelValue'],
          template: '<select :id="$attrs.id" :disabled="disabled"><option v-for="o in options" :key="String(o.value)">{{ o.label }}</option></select>',
        },
        MultiSelect: {
          props: ['modelValue', 'options'],
          template: '<div class="multiselect">{{ options.map(o => o.label).join(\'|\') }}</div>',
        },
        Button: {
          props: ['label', 'disabled'],
          emits: ['click'],
          template: '<button :disabled="disabled" @click="$emit(\'click\')">{{ label }}</button>',
        },
      },
    },
  })
}

describe('LocationFormDialog sharing', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    store.locations = [room]
    auth.isOrgWide = false
    departments.activeDepartmentId = 1
    store.updateLocation.mockResolvedValue(room)
    store.createLocation.mockResolvedValue({ ...room, id: 11 })
  })

  it('offers every other department for sharing and sends owner and sharing on save', async () => {
    const wrapper = render({ location: room })
    await wrapper.setProps({ modelValue: true })
    await flushPromises()

    expect(wrapper.find('.multiselect').text()).toBe('Einsatzabteilung|Kinderfeuerwehr')
    await wrapper.findAll('button').at(-1)!.trigger('click')
    await flushPromises()

    expect(store.updateLocation).toHaveBeenCalledWith(10, expect.objectContaining({ department: 1, shared_with: [2] }))
  })

  it('lets only organisation-wide users choose a central owner', async () => {
    const wrapper = render({ location: room })
    await wrapper.setProps({ modelValue: true })
    await flushPromises()
    expect(wrapper.find('#department').text()).not.toContain('Zentral')

    auth.isOrgWide = true
    const admin = render({ location: room })
    await admin.setProps({ modelValue: true })
    await flushPromises()
    expect(admin.find('#department').text()).toContain('Zentral')
    expect(admin.find('#department').text()).toContain('Kinderfeuerwehr')
  })

  it('creates a sublocation in the department and with the sharing of its parent', async () => {
    departments.activeDepartmentId = null
    const wrapper = render({ defaultParent: 10 })
    await wrapper.setProps({ modelValue: true })
    await flushPromises()
    expect(wrapper.find('#department').attributes('disabled')).toBeDefined()

    const vm = wrapper.vm as unknown as { form: { name: string } }
    vm.form.name = 'Regal 1'
    await flushPromises()
    await wrapper.findAll('button').at(-1)!.trigger('click')
    await flushPromises()

    expect(store.createLocation).toHaveBeenCalledWith(
      expect.objectContaining({ name: 'Regal 1', parent: 10, department: 1, shared_with: [2] })
    )
  })
})
