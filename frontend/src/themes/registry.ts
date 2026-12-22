// The themes and their code. Classic is part of the first page; each other theme (its frame, rows
// and stylesheet) is a file of its own that loads the first time it is shown. main.tsx starts
// loading the theme this browser showed last before the account has answered, so in the usual
// case nothing waits for it; AppShell shows the start-up frame until the theme in use is ready
// (useThemeReady in useUITheme.ts), so no list is drawn without its theme's styles.

import { create } from 'zustand'
import { classicParts } from './classic'
import { THEME_META } from './meta'
import type { ThemeDef, ThemeId, ThemeMeta, ThemeParts } from './types'

export const THEME_IDS: ThemeId[] = ['classic', 'office', 'focus', 'desk', 'cards']

export function isThemeId(v: unknown): v is ThemeId {
  return typeof v === 'string' && (THEME_IDS as string[]).includes(v)
}

export { THEME_META }

export const THEME_LIST: ThemeMeta[] = THEME_IDS.map((id) => THEME_META[id])

type LazyId = Exclude<ThemeId, 'classic'>

/** Each lazy theme's code. The import resolves once its stylesheet has loaded too. */
const LOADERS: Record<LazyId, () => Promise<{ default: ThemeParts }>> = {
  office: () => import('./office'),
  focus: () => import('./focus'),
  desk: () => import('./desk'),
  cards: () => import('./cards'),
}

interface ThemeCode {
  /** The themes whose code has loaded. */
  defs: Partial<Record<ThemeId, ThemeDef>>
  /** Themes whose code failed to load (offline before it was ever kept, or a replaced build). */
  failed: Partial<Record<ThemeId, boolean>>
  /** The theme on screen. While the chosen theme's code loads, the screen keeps this one. */
  shown: ThemeId | null
}

export const useThemeCode = create<ThemeCode>(() => ({
  defs: { classic: { ...THEME_META.classic, ...classicParts } },
  failed: {},
  shown: null,
}))

const pending = new Map<ThemeId, Promise<ThemeDef>>()

/** Load a theme's code and styles once; later calls get the same answer. A failed load is tried
 *  again on the next call. */
export function loadTheme(id: ThemeId): Promise<ThemeDef> {
  const have = useThemeCode.getState().defs[id]
  if (have) return Promise.resolve(have)
  let p = pending.get(id)
  if (!p) {
    p = LOADERS[id as LazyId]().then(
      (m) => {
        const def: ThemeDef = { ...THEME_META[id], ...m.default }
        useThemeCode.setState((s) => ({ defs: { ...s.defs, [id]: def }, failed: { ...s.failed, [id]: false } }))
        pending.delete(id)
        return def
      },
      (e: unknown) => {
        useThemeCode.setState((s) => ({ failed: { ...s.failed, [id]: true } }))
        pending.delete(id)
        throw e
      },
    )
    pending.set(id, p)
  }
  return p
}

/** Start loading a theme before it is needed (the style picker opening, a pointer on a choice). */
export function preloadTheme(id: unknown) {
  if (isThemeId(id)) loadTheme(id).catch(() => undefined)
}

/** Start loading every theme: the style picker or the command palette is open. */
export function preloadThemes() {
  THEME_IDS.forEach(preloadTheme)
}
