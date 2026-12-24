import { describe, expect, it } from 'vitest'
import { ownAddresses, recipientNames } from './recipients'

const name = (a: { email: string; name?: string }) => a.name || a.email.split('@')[0]

describe('recipientNames', () => {
  const mine = ownAddresses({ user: { email: 'Me@Example.com' }, identities: [{ email: 'work@corp.example', receives: ['team@corp.example'] }] })
  it('says "me" for my own addresses, first and once', () => {
    const r = recipientNames([{ email: 'bo@x.example', name: 'Bo' }, { email: 'me@example.com' }, { email: 'TEAM@corp.example' }, { email: 'cy@x.example', name: 'Cy' }], mine, 'me', name)
    expect(r).toEqual({ names: ['me', 'Bo', 'Cy'], more: 0 })
  })
  it('counts the rest past three', () => {
    const r = recipientNames(['a', 'b', 'c', 'd'].map((x) => ({ email: `${x}@x.example` })), mine, 'me', name)
    expect(r).toEqual({ names: ['a', 'b', 'c'], more: 1 })
  })
})
