import { describe, expect, it } from 'vitest'
import { clearUserStorage } from './userStorage'

function store(init: Record<string, string>) {
  const m = new Map(Object.entries(init))
  return {
    get length() { return m.size },
    key: (i: number) => [...m.keys()][i] ?? null,
    removeItem: (k: string) => void m.delete(k),
    keys: () => [...m.keys()].sort(),
  }
}

describe('clearUserStorage', () => {
  it('removes what the signed-in person searched and named, and keeps device preferences', () => {
    const s = store({
      'mailr.recentSearches': '["from:ann"]',
      'mailr.nav.collapsedLabels': '["Work"]',
      'mailr.nav.collapsedLabels.acct.3': '["x"]',
      'mailr.notes.panelList': '12',
      'mailr.calendar.draft.new': '{}',
      'mailr.theme': 'dark',
      'mailr.language': 'de',
    })
    clearUserStorage(s)
    expect(s.keys()).toEqual(['mailr.language', 'mailr.theme'])
  })
})
