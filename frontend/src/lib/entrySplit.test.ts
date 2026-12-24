// The first page leaves out code it does not show: the command palette with its item providers,
// the approval cards' server texts (about 27 kB) and the date-and-time field. A static import from
// a first-page module would pull them back into the entry chunk.
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'

const src = (p: string) => readFileSync(join(__dirname, '..', p), 'utf8')
const staticImports = (code: string) => [...code.matchAll(/^import\s+(?!type\b)[^'"]*['"]([^'"]+)['"]/gm)].map((m) => m[1])

describe('entry chunk split', () => {
  it('the palette host loads the palette on demand', () => {
    expect(staticImports(src('themes/shared/PaletteHost.tsx'))).not.toContain('./CommandPalette')
  })
  it('the approval bell does not need the cards’ server texts', () => {
    expect(staticImports(src('features/approvals/approvals.ts')).some((p) => p.includes('rail/assistant/cardRef'))).toBe(false)
  })
  it('the i18n module exports what the build\'s text plugin imports', () => {
    const plugin = /import \{ (\w+) \} from \$\{JSON\.stringify\(i18nEntry\)\}/.exec(readFileSync(new URL('../../vite.config.ts', import.meta.url), 'utf8'))![1]
    expect(src('i18n/index.ts')).toMatch(new RegExp(`export function ${plugin}\\b`))
  })
  it('copy-as-email renders with the page’s own React, not react-dom/server (197 kB)', () => {
    expect(src('features/rail/assistant/AssistantPanel.tsx')).not.toMatch(/react-dom\/server/)
  })
  it('the snooze and remind sheets load the date-and-time field on demand', () => {
    for (const f of ['features/mail/menus.tsx', 'features/rail/QuickSheet.tsx', 'features/reminders/WhenSheet.tsx', 'features/notes/remind.tsx']) {
      expect(staticImports(src(f)), f).not.toContain('../calendar/fields')
    }
  })
})
