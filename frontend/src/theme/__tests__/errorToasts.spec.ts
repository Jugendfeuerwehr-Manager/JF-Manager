import { describe, expect, it } from 'vitest'

/** A message that says why something failed has to stay long enough to be read (#110). */
const sources = import.meta.glob(['/src/**/*.vue', '/src/**/*.ts', '!/src/**/__tests__/**'], {
  query: '?raw',
  import: 'default',
  eager: true,
}) as Record<string, string>

// Changed separately in #112.
const PENDING = ['/src/components/settings/organisms/EmailTemplateEditor.vue']

describe('error toasts', () => {
  it('stay at least eight seconds', () => {
    const offenders = Object.entries(sources)
      .filter(([file]) => !PENDING.includes(file))
      .flatMap(([file, source]) =>
        [...source.matchAll(/\{[^{}]*severity: 'error'(?:[^{}]|\{[^{}]*\})*?life: ([\d_]+)/g)]
          .filter((match) => Number(match[1]!.replace(/_/g, '')) < 8000)
          .map(() => file),
      )
    expect(offenders).toEqual([])
  })
})
