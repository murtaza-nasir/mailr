import { describe, expect, it } from 'vitest'
import { ownChanges } from './ownChanges'

describe('ownChanges', () => {
  it('knows the conversations this tab just changed, for a few seconds', () => {
    const own = ownChanges(5000)
    own.note([1, 2], 1000)
    expect(own.all(new Set([1, 2]), 3000)).toBe(true)
    expect(own.all(new Set([1]), 5900)).toBe(true)
    expect(own.all(new Set([1, 2]), 6100)).toBe(false)
  })
  it('a change that names another conversation, or none, is not all its own', () => {
    const own = ownChanges(5000)
    own.note([1], 0)
    expect(own.all(new Set([1, 3]), 10)).toBe(false)
    expect(own.all('all', 10)).toBe(false)
    expect(own.all(new Set(), 10)).toBe(false)
  })
})
