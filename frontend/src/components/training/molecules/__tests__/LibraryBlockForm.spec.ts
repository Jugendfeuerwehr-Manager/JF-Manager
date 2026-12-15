import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import LibraryBlockForm from '../LibraryBlockForm.vue'
import BlockFormFields from '../BlockFormFields.vue'
import BlockResourcesFields from '../BlockResourcesFields.vue'
import { useLibraryStore } from '@/stores/library'
import type { LibraryBlockDetail } from '@/types/training'

vi.mock('primevue/usetoast', () => ({ useToast: () => ({ add: vi.fn() }) }))

const api = vi.hoisted(() => ({ update: vi.fn(), materialOptions: vi.fn() }))
vi.mock('@/api/training', () => ({
  libraryApi: { update: api.update, materialOptions: api.materialOptions },
  libraryCategoriesApi: { list: async () => ({ data: { results: [] } }) },
  libraryTagsApi: { list: async () => ({ data: { results: [] } }) },
  trainingSessionsApi: {},
}))

const detail: LibraryBlockDetail = {
  id: 4, export_uuid: 'u', title: 'Mastwurf', description: 'Kurz', content: '<p>Ablauf</p>',
  learning_objective: 'Ziel', safety_notes: '', materials: [{ id: 1, item: null, variant: null, quantity: 2, label: 'Rundholz' }],
  default_duration_minutes: 30, category: null, tags: [], color: '', nextcloud_folder_url: '', is_public: false,
  source_instance_url: '', created_by: null, created_at: '', updated_at: '', media: [], usage_count: 0, last_used_date: null, can_edit: true,
}

const stubs = {
  InputText: true, InputNumber: true, Textarea: true, Select: true, MultiSelect: true, Checkbox: true,
  BlockEditor: true, AssetPanel: true, AutoComplete: true, Message: true,
  Button: { props: ['label', 'type'], template: '<button :type="type ?? \'button\'">{{ label }}</button>' },
}

describe('LibraryBlockForm', () => {
  it('uses the shared block form and searches central items for material', async () => {
    setActivePinia(createPinia())
    api.materialOptions.mockResolvedValue({ data: [] })
    const wrapper = mount(LibraryBlockForm, { props: { initialData: detail }, global: { stubs } })
    await flushPromises()
    const fields = wrapper.findComponent(BlockFormFields)
    expect(fields.props('modelValue')).toMatchObject({ title: 'Mastwurf', duration_minutes: 30, learning_objective: 'Ziel' })
    const resources = wrapper.findComponent(BlockResourcesFields)
    expect(resources.props('showInstructors')).toBe(false)
    await resources.props('searchMaterials')!('leine')
    expect(api.materialOptions).toHaveBeenCalledWith('leine')
  })

  it('saves library names for the shared fields and drops empty material rows', async () => {
    setActivePinia(createPinia())
    api.update.mockResolvedValue({ data: { ...detail, materials: [] } })
    const wrapper = mount(LibraryBlockForm, { props: { initialData: detail }, global: { stubs } })
    await flushPromises()
    const fields = wrapper.findComponent(BlockFormFields)
    fields.vm.$emit('update:modelValue', {
      ...fields.props('modelValue'),
      duration_minutes: 45,
      materials: [...fields.props('modelValue').materials, { item: null, variant: null, quantity: 1, label: ' ' }],
    })
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    const payload = api.update.mock.calls[0]![1]
    expect(payload).toMatchObject({ default_duration_minutes: 45, description: 'Kurz', learning_objective: 'Ziel' })
    expect(payload).not.toHaveProperty('duration_minutes')
    expect(payload.materials).toEqual([{ id: 1, item: null, variant: null, quantity: 2, label: 'Rundholz' }])
    expect(wrapper.emitted('success')).toEqual([[4]])
    expect(useLibraryStore().error).toBeNull()
  })
})
