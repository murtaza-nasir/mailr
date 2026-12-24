import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { abortLater } from './abortLater'

describe('abortLater', () => {
  beforeEach(() => vi.useFakeTimers())
  afterEach(() => vi.useRealTimers())

  it('aborts the stream that was running when Stop was pressed', () => {
    const ac = new AbortController()
    const ref = { current: ac as AbortController | null }
    abortLater(ref, 8000)
    vi.advanceTimersByTime(8000)
    expect(ac.signal.aborted).toBe(true)
  })

  it('leaves the next turn alone when the stopped turn ended in time', () => {
    const first = new AbortController()
    const ref = { current: first as AbortController | null }
    abortLater(ref, 8000)
    ref.current = null // the stopped turn ended
    const next = new AbortController()
    ref.current = next // a new message was sent
    vi.advanceTimersByTime(8000)
    expect(next.signal.aborted).toBe(false)
    expect(first.signal.aborted).toBe(false)
  })
})
