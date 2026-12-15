import { describe, expect, it } from 'vitest'
import { noteExcerpt } from '../noteText'

describe('noteExcerpt (issue #58)', () => {
  it('flattens rich text into one line', () => {
    expect(noteExcerpt({ notes: '<p>Hat <strong>super</strong> mitgemacht.</p><ul><li>Knoten</li><li>Funk</li></ul>', concealed: false }))
      .toBe('Hat super mitgemacht. Knoten Funk')
  })

  it('never shows text of entries visible to parents', () => {
    expect(noteExcerpt({ notes: null, concealed: true })).toBe('Für Eltern sichtbar – Text verschlüsselt')
  })

  it('returns an empty string without text', () => {
    expect(noteExcerpt({ notes: '', concealed: false })).toBe('')
  })
})
