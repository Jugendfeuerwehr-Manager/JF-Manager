import { describe, expect, it } from 'vitest'

/**
 * App.vue renders the one Toast and the one ungrouped question dialog. Extra
 * copies show every toast twice and stack identical questions.
 */
const sources = import.meta.glob('/src/**/*.{vue,ts}', { query: '?raw', import: 'default', eager: true }) as Record<string, string>

const filesWith = (pattern: RegExp, ...allowed: string[]) => Object.entries(sources)
  .filter(([file]) => !file.includes('/__tests__/') && !allowed.includes(file))
  .filter(([, source]) => pattern.test(source))
  .map(([file]) => file)
  .sort()

describe('global overlays', () => {
  it('keeps the ungrouped Toast and question dialog in App.vue only', () => {
    expect(filesWith(/<Toast\s*\/>|<(App)?ConfirmDialog\s*\/>/, '/src/App.vue')).toEqual([])
  })

  it('asks questions through the shared AppConfirmDialog, never through the browser', () => {
    expect(filesWith(/window\.confirm\(|window\.prompt\(/)).toEqual([])
    expect(filesWith(/from 'primevue\/confirmdialog'/, '/src/components/common/AppConfirmDialog.vue')).toEqual([])
  })

  it('opens new windows through the shared AppDialog', () => {
    // The global search has a frame of its own: no header, and the whole screen on tablets as well.
    expect(filesWith(
      /from 'primevue\/dialog'/,
      '/src/components/common/AppDialog.vue',
      '/src/components/search/organisms/GlobalSearch.vue',
    )).toEqual([])
    expect(filesWith(/<dialog\b/)).toEqual([])
    expect(filesWith(/from 'primevue\/drawer'/, '/src/components/common/AppDrawer.vue')).toEqual([])
  })
})
