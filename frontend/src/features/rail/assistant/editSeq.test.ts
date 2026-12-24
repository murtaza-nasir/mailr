import { describe, expect, it } from 'vitest'
import { takeDraftEdit } from './editSeq'

const mem = () => {
  const m = new Map<string, string>()
  return { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => void m.set(k, v) }
}

describe('takeDraftEdit', () => {
  it('applies an edit once, even when the stream is replayed from the start', () => {
    const s = mem()
    expect(takeDraftEdit(s, 'chat1', '42', 5)).toBe(true)
    expect(takeDraftEdit(s, 'chat1', '42', 5)).toBe(false)
    expect(takeDraftEdit(s, 'chat1', '42', 3)).toBe(false)
    expect(takeDraftEdit(s, 'chat1', '42', 9)).toBe(true)
  })
  it('keeps drafts and chats apart, and applies edits without a seq', () => {
    const s = mem()
    expect(takeDraftEdit(s, 'chat1', '42', 5)).toBe(true)
    expect(takeDraftEdit(s, 'chat1', '43', 5)).toBe(true)
    expect(takeDraftEdit(s, 'chat2', '42', 5)).toBe(true)
    expect(takeDraftEdit(s, 'chat1', '42', undefined)).toBe(true)
  })
})
