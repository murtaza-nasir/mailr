// Counts in Tables are whole translated phrases ("3 Zeilen"), not an English noun inside a
// translated pattern ("3 rows" on a German table card).
import { describe, expect, it } from 'vitest'
import de from '../../locales/de.json'
import en from '../../locales/en.json'
import { countText } from './model'

const model = (t: unknown) => (t as { tables: { model: Record<string, string> } }).tables.model

describe('countText', () => {
  it('says the count with its noun', () => {
    expect(countText(1, 'row')).toBe('1 row')
    expect(countText(3, 'cell')).toBe('3 cells')
    expect(countText(2, 'value')).toBe('2 values')
  })
  it('has a translated phrase per noun, and no pattern that takes an English word', () => {
    for (const lang of [en, de]) {
      const m = model(lang)
      expect(Object.keys(m).filter((k) => /^s_/.test(k))).toEqual([])
      for (const k of ['rows_one', 'rows_other', 'cells_other', 'values_other']) expect(m[k]).toMatch(/\{\{count\}\}/)
    }
    expect(model(de).rows_other).toBe('{{count}} Zeilen')
  })
})
