import { afterEach, describe, expect, it } from 'vitest'
import { liveCounts } from './liveState'
import { livePoll } from './livePoll'

describe('livePoll', () => {
  afterEach(() => liveCounts.set(false))
  it('polls at its own pace while the live stream is down', () => {
    liveCounts.set(false)
    expect(livePoll(30_000)()).toBe(30_000)
  })
  it('only checks now and then while the live stream brings the changes', () => {
    liveCounts.set(true)
    expect(livePoll(30_000)()).toBe(300_000)
  })
})
