import { describe, expect, it } from 'vitest'
import { groupSenders } from './reviewGroups'

const it_ = (id: number, from: string, email: string, orig = 'archive') => ({ id, from, email, orig })

describe('groupSenders', () => {
  it('gives two addresses with one display name a row each', () => {
    const items = [it_(1, 'Amazon', 'orders@amazon.example'), it_(2, 'Amazon', 'marketing@amazon.example'), it_(3, 'Amazon', 'orders@amazon.example')]
    const rows = groupSenders(items, items, 'archive')
    expect(rows.map((r) => [r.email, r.items.map((i) => i.id), r.sameName])).toEqual([
      ['orders@amazon.example', [1, 3], true],
      ['marketing@amazon.example', [2], true],
    ])
    // "Always …" for a row covers that address's proposed conversations only.
    expect(rows[1].all.map((i) => i.id)).toEqual([2])
  })
  it('counts only the conversations the review proposed for this move in all', () => {
    const everything = [it_(1, 'Ann', 'ann@x.example'), it_(2, 'Ann', 'ann@x.example', 'trash')]
    const rows = groupSenders([everything[0]], everything, 'archive')
    expect(rows[0].all.map((i) => i.id)).toEqual([1])
    expect(rows[0].sameName).toBe(false)
  })
})
