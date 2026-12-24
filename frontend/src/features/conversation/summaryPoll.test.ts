import { describe, expect, it } from 'vitest'
import { nextSummaryPoll } from './summaryPoll'

describe('nextSummaryPoll', () => {
  it('backs off and stops after two minutes', () => {
    expect([0, 1, 2, 3, 4, 5].map((n) => nextSummaryPoll(1000, n))).toEqual([3000, 6000, 12000, 24000, 30000, 30000])
    expect(nextSummaryPoll(120_000, 2)).toBe(false)
  })
})
