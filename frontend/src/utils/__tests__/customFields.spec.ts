import { describe, expect, it } from 'vitest'
import { customFieldLabel, parseSpreadsheetCells } from '../customFields'

describe('own fields of document templates', () => {
  it('turns the name in the file into a label', () => {
    expect(customFieldLabel('jahr_der_ehrung')).toBe('Jahr der ehrung')
    expect(customFieldLabel('übung')).toBe('Übung')
  })

  it('reads cells copied from a spreadsheet', () => {
    expect(parseSpreadsheetCells('1\r\n\r\n3\r\n')).toEqual([['1'], [''], ['3']])
    expect(parseSpreadsheetCells('a\tb\n\tc')).toEqual([['a', 'b'], ['', 'c']])
    expect(parseSpreadsheetCells('Gold')).toEqual([['Gold']])
  })

  it('keeps line breaks and quotes inside a cell', () => {
    expect(parseSpreadsheetCells('"Zeile 1\nmit ""Zitat"""\tb\n"nur" Text')).toEqual([
      ['Zeile 1\nmit "Zitat"', 'b'],
      ['"nur" Text'],
    ])
  })
})
