import { describe, expect, it } from 'vitest'
import { searchSettings } from '../settingsSearch'
import type { SettingsNavGroup, SettingsTab } from '@/types/settings'

const page = (id: SettingsTab['id'], title: string): SettingsTab => ({ id, title, icon: 'pi pi-cog', description: '' })
const groups: SettingsNavGroup[] = [{
  label: 'Organisation',
  topics: [{ key: 'appearance', title: 'Auftritt', icon: '', description: '', to: '/settings/general', pages: [page('general', 'Name & Farbe'), page('login', 'Anmeldeseite')] }],
}]

describe('search in the settings', () => {
  it('finds a single setting by its name or another word and says where it is', () => {
    expect(searchSettings(groups, 'wappen')).toEqual([{ label: 'Logo', place: 'Auftritt · Name & Farbe', icon: 'pi pi-cog', to: '/settings/general' }])
    expect(searchSettings(groups, 'anmeldeseite')[0]).toMatchObject({ label: 'Anmeldeseite', to: '/settings/login' })
  })

  it('offers nothing this account may not open', () => {
    expect(searchSettings(groups, 'smtp')).toEqual([])
    expect(searchSettings(groups, '  ')).toEqual([])
  })
})
