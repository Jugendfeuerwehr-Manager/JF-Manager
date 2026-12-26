import { describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { defineComponent, h, nextTick, ref } from 'vue'
import { useSettingsChanges, useSettingsForms, type SettingsFormEntry } from '../useSettingsForms'

function entry(title: string, patch: Partial<SettingsFormEntry> = {}) {
  const dirty = ref(true)
  const saving = ref(false)
  const save = vi.fn(async () => {
    saving.value = true
    await nextTick()
    dirty.value = false
    saving.value = false
  })
  const reset = vi.fn(() => { dirty.value = false })
  return { entry: { title, dirty: () => dirty.value, saving: () => saving.value, save, reset, ...patch }, dirty, save, reset }
}

function page(...entries: SettingsFormEntry[]) {
  return mount(defineComponent({ setup() { entries.forEach(useSettingsChanges); return () => h('div') } }))
}

describe('shared save bar of the settings', () => {
  it('names every form with changes and saves them one after the other', async () => {
    const times = entry('Übliche Zeiten')
    const push = entry('Push')
    const wrapper = page(times.entry, push.entry)
    const forms = useSettingsForms()
    expect(forms.items.value).toEqual(['Übliche Zeiten', 'Push'])
    await forms.saveAll()
    expect(times.save).toHaveBeenCalledOnce()
    expect(push.save).toHaveBeenCalledOnce()
    expect(times.save.mock.invocationCallOrder[0]!).toBeLessThan(push.save.mock.invocationCallOrder[0]!)
    expect(forms.dirty.value).toBe(false)
    wrapper.unmount()
  })

  it('stops at a form that cannot be saved', async () => {
    const invalid = entry('LDAP', { save: () => false })
    const next = entry('Push')
    const wrapper = page(invalid.entry, next.entry)
    await useSettingsForms().saveAll()
    expect(next.save).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('discards all changes and forgets forms that left the page', () => {
    const times = entry('Übliche Zeiten')
    const push = entry('Push')
    const wrapper = page(times.entry, push.entry)
    const forms = useSettingsForms()
    push.dirty.value = false
    forms.resetAll()
    expect(times.reset).toHaveBeenCalledOnce()
    expect(push.reset).not.toHaveBeenCalled()
    times.dirty.value = true
    wrapper.unmount()
    expect(forms.dirty.value).toBe(false)
  })
})
