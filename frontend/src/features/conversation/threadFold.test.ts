import { describe, expect, it } from 'vitest'
import { foldThread, isFold } from './threadFold'

const msgs = (n: number) => Array.from({ length: n }, (_, i) => ({ id: i + 1 }))
const shape = (xs: ReturnType<typeof foldThread<{ id: number }>>) => xs.map((x) => (isFold(x) ? `[${x.fold.length}]` : x.id))

describe('foldThread', () => {
  it('folds the read middle of a long thread', () => {
    expect(shape(foldThread(msgs(14), new Set([14])))).toEqual([1, '[11]', 13, 14])
  })
  it('keeps every unread message in view', () => {
    // 14 messages, all unread: nothing hides behind a pill.
    expect(shape(foldThread(msgs(14), new Set(msgs(14).map((m) => m.id))))).toEqual(msgs(14).map((m) => m.id))
  })
  it('folds only the runs of read messages around unread ones', () => {
    // 10 messages, 5-10 new since the last visit.
    expect(shape(foldThread(msgs(10), new Set([5, 6, 7, 8, 9, 10])))).toEqual([1, '[3]', 5, 6, 7, 8, 9, 10])
    expect(shape(foldThread(msgs(12), new Set([6])))).toEqual([1, '[4]', 6, '[4]', 11, 12])
  })
  it('shows a run of one instead of a pill', () => {
    expect(shape(foldThread(msgs(6), new Set([3])))).toEqual([1, 2, 3, 4, 5, 6])
  })
  it('leaves short threads alone', () => {
    expect(shape(foldThread(msgs(4), new Set()))).toEqual([1, 2, 3, 4])
  })
})
