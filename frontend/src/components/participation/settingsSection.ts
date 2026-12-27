import type { InjectionKey } from 'vue'
import type { SettingsKey } from './participationSummary'

/** The section the settings page was opened for; it starts unfolded and in view. */
export const OPEN_SECTION: InjectionKey<SettingsKey | null> = Symbol('open-settings-section')
