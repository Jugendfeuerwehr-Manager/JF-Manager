/** Same spelling rules as the server (backend/search/text.py): ä=ae, ö=oe, ü=ue, ß=ss, any case. */
const LETTERS: Record<string, string> = { ä: 'ae', ö: 'oe', ü: 'ue', ß: 'ss' }

export function foldText(text: string): string {
  return text.normalize('NFC').toLowerCase().replace(/[äöüß]/g, letter => LETTERS[letter] ?? letter)
}

export function searchWords(query: string): string[] {
  return foldText(query).split(/\s+/).filter(Boolean)
}

/** Every word of the query occurs in the text. */
export function matchesAllWords(text: string, query: string): boolean {
  const folded = foldText(text)
  return searchWords(query).every(word => folded.includes(word))
}

export interface TextPart {
  text: string
  hit: boolean
}

/** Splits a title into matching and other parts; "krue" marks "Krü" in "Krüger". */
export function highlightParts(title: string, query: string): TextPart[] {
  const characters = [...title.normalize('NFC')]
  let folded = ''
  const owner: number[] = []
  characters.forEach((character, index) => {
    const spelling = foldText(character)
    folded += spelling
    for (let i = 0; i < spelling.length; i++) owner.push(index)
  })

  const marked = new Set<number>()
  for (const word of searchWords(query)) {
    for (let at = folded.indexOf(word); at >= 0; at = folded.indexOf(word, at + 1)) {
      for (let i = at; i < at + word.length; i++) marked.add(owner[i]!)
    }
  }

  const parts: TextPart[] = []
  characters.forEach((character, index) => {
    const hit = marked.has(index)
    const last = parts[parts.length - 1]
    if (last?.hit === hit) last.text += character
    else parts.push({ text: character, hit })
  })
  return parts
}
