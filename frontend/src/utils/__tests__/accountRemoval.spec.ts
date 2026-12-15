import { describe, expect, it } from 'vitest'
import { accountRemovalMessage } from '@/utils/accountRemoval'

describe('accountRemovalMessage', () => {
  it('announces a full deletion when nothing refers to the account', () => {
    const text = accountRemovalMessage({ mode: 'delete', blocker: null, detail: null, references: [] }, 'max')
    expect(text).toContain('vollständig gelöscht')
    expect(text).not.toContain('anonymisiert')
  })

  it('names the histories that make it an anonymization', () => {
    const text = accountRemovalMessage(
      {
        mode: 'anonymize',
        blocker: null,
        detail: null,
        references: [
          { label: 'Bestellungen', count: 3 },
          { label: 'Inventuren', count: 1 },
        ],
      },
      'max',
    )
    expect(text).toContain('Bestellungen (3), Inventuren (1)')
    expect(text).toContain('sofort anonymisiert')
  })
})
