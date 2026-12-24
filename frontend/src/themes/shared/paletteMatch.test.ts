import { describe, expect, it } from 'vitest'
import { paletteMatch } from './paletteMatch'

describe('paletteMatch', () => {
  it('finds a typed part anywhere in the name, the hint and the section', () => {
    expect(paletteMatch('Archive Mail', '', ['arch'])).toBe(true)
    expect(paletteMatch('Settings: Archive', 'Mail › Reading', ['read'])).toBe(true)
  })
  it('finds a section’s extra words only from the start of a word', () => {
    // "arch" is inside "search": Settings: Writing (which holds web search) is no match for it.
    expect(paletteMatch('Settings: Writing', 'Mail', ['arch'], 'web search tone')).toBe(false)
    expect(paletteMatch('Settings: Writing', 'Mail', ['sear'], 'web search tone')).toBe(true)
    expect(paletteMatch('Settings: Writing', 'Mail', ['writ', 'tone'], 'web search tone')).toBe(true)
  })
  it('settings entries match from word starts in their names too', () => {
    expect(paletteMatch('Settings: Web search', 'Admin', ['arch'], '', true)).toBe(false)
    expect(paletteMatch('Settings: Archive', 'Mail › Reading', ['arch'], '', true)).toBe(true)
  })
})
