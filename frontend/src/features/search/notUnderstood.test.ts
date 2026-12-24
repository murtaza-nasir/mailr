import { describe, expect, it } from 'vitest'
import { notUnderstoodIn } from './notUnderstood'

describe('notUnderstoodIn', () => {
  it('reads the terms from a loaded page of this search', () => {
    const entries: [readonly unknown[], unknown][] = [
      [['conversations', { view: 'inbox' }], { items: [] }],
      [['conversations', { view: 'search', q: 'is:bogus x' }], { items: [], not_understood: ['is:bogus'] }],
    ]
    expect(notUnderstoodIn(entries, 'is:bogus x')).toEqual(['is:bogus'])
    expect(notUnderstoodIn(entries, 'x')).toEqual([])
  })
})
