import { describe, expect, it } from 'vitest'
import { imagesShownByDefault, mergeLocalTrusted, syncTrusted, withTrusted } from './imageTrust'

describe('image trust', () => {
  it('follows the account list, whatever the case of the address', () => {
    syncTrusted(['news@shop.example'])
    expect(imagesShownByDefault('ask', false, 'News@Shop.example')).toBe(true)
    expect(imagesShownByDefault('ask', true, 'news@shop.example')).toBe(false)
    syncTrusted([])
    expect(imagesShownByDefault('ask', false, 'news@shop.example')).toBe(false)
  })
  it('adds a sender once, newest last', () => {
    expect(withTrusted(['a@x.example', 'b@x.example'], 'A@x.example')).toEqual(['b@x.example', 'a@x.example'])
  })
  it('moves this browser\'s old list into the account once', () => {
    const m = new Map([['mailr.imagesAllowed', JSON.stringify(['Old@x.example', 'a@x.example', 'junk'])]])
    const store = { getItem: (k: string) => m.get(k) ?? null, removeItem: (k: string) => void m.delete(k) }
    expect(mergeLocalTrusted(store, ['a@x.example'])).toEqual(['a@x.example', 'old@x.example'])
    expect(mergeLocalTrusted(store, ['a@x.example'])).toBeNull()
  })
})
