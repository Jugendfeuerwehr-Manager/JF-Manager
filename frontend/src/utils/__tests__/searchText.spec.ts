import { describe, expect, it } from 'vitest'
import { foldText, highlightParts, matchesAllWords } from '../searchText'

describe('search text', () => {
  it('spells umlauts like the server', () => {
    expect(foldText('Größe ÄÖÜ')).toBe('groesse aeoeue')
    expect(matchesAllWords('Material ausgeben Inventar', 'inv ausg')).toBe(true)
    expect(matchesAllWords('Material ausgeben', 'inventur')).toBe(false)
  })

  it('marks whole letters even if the query spells them differently', () => {
    const marked = (title: string, query: string) => highlightParts(title, query).filter(part => part.hit).map(part => part.text)
    expect(marked('Lena Krüger', 'krue')).toEqual(['Krü'])
    expect(marked('Lena Krüger', 'krü lena')).toEqual(['Lena', 'Krü'])
    expect(marked('Lena Krüger', 'xyz')).toEqual([])
    expect(highlightParts('Lena', '')).toEqual([{ text: 'Lena', hit: false }])
  })
})
