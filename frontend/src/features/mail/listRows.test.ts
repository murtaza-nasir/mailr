import { afterEach, describe, expect, it, vi } from 'vitest'
import type { ConversationSummary } from '../../api/types'
import { beginUserChange, userChanging, USER_CHANGE_GRACE_MS } from '../../lib/userChange'
import { anchorShift, changeWaits, cursorAfter, goneBut, goneIds, NONE, shownRows, steadyRows, withSpares, type Steady } from './listRows'

const row = (id: number, extra: Partial<ConversationSummary> = {}) => ({ id, unread_count: 0, starred: false, ...extra }) as ConversationSummary
const ids = (rows: ConversationSummary[]) => rows.map((c) => c.id)

describe('spare rows', () => {
  it('shows only the first rows of a section that fetched spares', () => {
    const pool = [1, 2, 3, 4, 5, 6].map((i) => row(i))
    expect(ids(shownRows(pool, 3))).toEqual([1, 2, 3])
  })
  it('fills the place of a row that left with the next spare', () => {
    const pool = [1, 2, 3, 4, 5].map((i) => row(i))
    const after = pool.filter((c) => c.id !== 2)
    expect(ids(shownRows(after, 3))).toEqual([1, 3, 4])
  })
  it('gets shorter only when no spares are left', () => {
    const pool = [1, 2, 3, 4].map((i) => row(i))
    expect(shownRows(pool.filter((c) => c.id !== 1), 3)).toHaveLength(3)
    expect(shownRows(pool.filter((c) => c.id !== 1 && c.id !== 2), 3)).toHaveLength(2)
  })
  it('keeps the same array when the list is short enough', () => {
    const pool = [row(1), row(2)]
    expect(shownRows(pool, 3)).toBe(pool)
  })
  it('puts the next page\'s first rows after the page, without rows the page already has', () => {
    const page = [row(1), row(2), row(3)]
    expect(ids(withSpares(page, [row(3), row(4), row(5)]))).toEqual([1, 2, 3, 4, 5])
    expect(withSpares(page, [])).toBe(page)
    expect(withSpares(page, [row(2)])).toBe(page)
  })
  it('lets a held row take a spare\'s place', () => {
    // The open conversation left the server's list (read in an Unread section): it is held in
    // its old place, and the section keeps three rows.
    const pool = [1, 3, 4, 5].map((i) => row(i))
    const held = [...pool]
    held.splice(1, 0, row(2))
    expect(ids(shownRows(held, 3))).toEqual([1, 2, 3])
  })
})

describe('a still list under the pointer', () => {
  const steady = (key: string, rows: ConversationSummary[]): Steady => ({ key, rows, out: rows })

  it('shows the first rows of a list at once', () => {
    const rows = [row(1)]
    expect(steadyRows(null, 'a', rows, true)).toBe(rows)
  })
  it('keeps the old order of rows while a change waits', () => {
    const before = [row(1), row(2), row(3)]
    const fresh = [row(9), row(1), row(2)]
    expect(ids(steadyRows(steady('a', before), 'a', fresh, true))).toEqual([1, 2, 3])
  })
  it('shows each kept row with its latest state', () => {
    const before = [row(1), row(2), row(3)]
    const fresh = [row(9), row(1, { starred: true }), row(2)]
    const out = steadyRows(steady('a', before), 'a', fresh, true)
    expect(out[0].starred).toBe(true)
    expect(out[2]).toBe(before[2])
  })
  it('keeps a row another device removed until the change shows', () => {
    const before = [row(1), row(2), row(3)]
    expect(ids(steadyRows(steady('a', before), 'a', [row(1), row(3)], true))).toEqual([1, 2, 3])
  })
  it('shows a change that keeps the order at once', () => {
    const before = [row(1), row(2)]
    const fresh = [row(1, { unread_count: 1 }), row(2)]
    expect(steadyRows(steady('a', before), 'a', fresh, true)).toBe(fresh)
  })
  it('shows the change when nothing waits, and another list at once', () => {
    const before = [row(1), row(2)]
    const fresh = [row(9), row(1)]
    expect(steadyRows(steady('a', before), 'a', fresh, false)).toBe(fresh)
    expect(steadyRows(steady('a', before), 'b', fresh, true)).toBe(fresh)
  })
  it('returns the same array while nothing new arrives', () => {
    const before = [row(1), row(2)]
    const prev = { key: 'a', rows: [row(9), before[0]], out: before }
    expect(steadyRows(prev, 'a', prev.rows, true)).toBe(before)
  })
})

describe('when a change waits', () => {
  afterEach(() => vi.useRealTimers())

  it('waits only while the pointer moves over the list and the user is not acting', () => {
    expect(changeWaits(true, false)).toBe(true)
    expect(changeWaits(false, false)).toBe(false)
    expect(changeWaits(true, true)).toBe(false)
  })
  it('counts the user\'s action as under way until its refetch, and half a second after', () => {
    vi.useFakeTimers()
    const start = Date.now() + 60_000
    vi.setSystemTime(start)
    expect(userChanging()).toBe(false)
    const end = beginUserChange()
    expect(userChanging()).toBe(true)
    vi.setSystemTime(start + 3000)
    expect(userChanging()).toBe(true)
    end()
    end() // a second call changes nothing
    expect(userChanging()).toBe(true)
    expect(userChanging(start + 3000 + USER_CHANGE_GRACE_MS - 1)).toBe(true)
    expect(userChanging(start + 3000 + USER_CHANGE_GRACE_MS)).toBe(false)
  })
})

// The server's cursor (backend api/mail_read.py _encode_cursor): URL-safe base64 of JSON, padded.
const enc = (parts: unknown[]) => btoa(JSON.stringify(parts)).replace(/\+/g, '-').replace(/\//g, '_')
const dec = (cur: string | null) => JSON.parse(atob(cur!.replace(/-/g, '+').replace(/_/g, '/'))) as unknown[]
const at = (id: number, last_date: string | null) => row(id, { last_date })

describe('the next page after the rows on screen', () => {
  const page = [at(9, '2026-12-15T10:00:00+00:00'), at(8, '2026-12-15T09:00:00.500000+00:00'), at(7, '2026-12-15T09:00:00+00:00')]
  const serverNext = enc(['2026-12-15T09:00:00+00:00', 7, 40, false, 'abc123'])

  it('keeps the server\'s cursor when the page ends where the server\'s did', () => {
    expect(cursorAfter(page, serverNext)).toBe(serverNext)
  })
  it('starts after a spare that took a deleted row\'s place, with the server\'s total', () => {
    const spare = at(6, '2026-12-14T23:00:00.000123+00:00')
    const shown = [page[0], page[2], spare]
    expect(dec(cursorAfter(shown, serverNext))).toEqual(['2026-12-14T23:00:00.000123+00:00', 6, 40, false, 'abc123'])
  })
  it('starts after the oldest row on screen, not the last drawn one', () => {
    // Row 8 got a reply on another device and waits under the pointer in its old place.
    const shown = [page[0], page[2], at(8, '2026-12-15T11:00:00+00:00')]
    expect(cursorAfter(shown, serverNext)).toBe(serverNext)
  })
  it('sorts microseconds and undated rows as the server does', () => {
    const shown = [at(5, '2026-12-15T09:00:00.000002+00:00'), at(4, '2026-12-15T09:00:00.000001+00:00'), at(3, null), at(2, '2026-12-15T08:00:00+00:00')]
    expect(dec(cursorAfter(shown, serverNext)).slice(0, 2)).toEqual([null, 3])
  })
  it('takes the last row on screen among rows of the same date', () => {
    const shown = [at(9, '2026-12-15T09:00:00+00:00'), at(1, '2026-12-15T09:00:00+00:00'), at(5, '2026-12-15T09:00:00+00:00')]
    expect(dec(cursorAfter(shown, serverNext)).slice(0, 2)).toEqual(['2026-12-15T09:00:00+00:00', 5])
  })
  it('has no next page when the server has none, unless rows were pushed off screen', () => {
    expect(cursorAfter(page, null)).toBeNull()
    expect(dec(cursorAfter(page.slice(0, 2), null, true))).toEqual(['2026-12-15T09:00:00.500000+00:00', 8])
  })
  it('keeps a cursor it cannot read as it is', () => {
    expect(cursorAfter([page[0]], 'not-base64!')).toBe('not-base64!')
  })
})

describe('rows shown as gone', () => {
  const r1 = at(1, '2026-12-15T12:00:00+00:00')
  const r2 = at(2, '2026-12-15T11:00:00+00:00')
  const r3 = at(3, '2026-12-15T10:00:00+00:00')
  it('are the rows shown that the latest rows no longer have', () => {
    const out = [r1, r2, r3]
    expect([...goneIds(out, [r1, r3])]).toEqual([2])
    expect(goneIds(out, out)).toBe(NONE)
    expect(goneIds(out, [r3, r2, r1, at(4, '2026-12-15T09:00:00+00:00')])).toBe(NONE)
    expect([...goneIds(out, [])]).toEqual([1, 2, 3])
  })
  it('leave out a row that only slid past the rows fetched', () => {
    // New mail on top pushed row 3 to the next page, whose rows are still loading.
    expect(goneIds([r1, r2, r3], [at(9, '2026-12-15T13:00:00+00:00'), r1, r2])).toBe(NONE)
  })
  it('never include the held row', () => {
    const gone = new Set([2, 5])
    expect([...goneBut(gone, 2)]).toEqual([5])
    expect(goneBut(gone, 7)).toBe(gone)
    expect(goneBut(new Set([2]), 2)).toBe(NONE)
  })
  it('come with steadyRows: a change that waits keeps them in place', () => {
    const before = [r1, r2, r3]
    const fresh = [r1, r3]
    const out = steadyRows({ key: 'a', rows: before, out: before }, 'a', fresh, true)
    expect(ids(out)).toEqual([1, 2, 3])
    expect([...goneIds(out, fresh)]).toEqual([2])
    expect(goneIds(steadyRows({ key: 'a', rows: before, out: before }, 'a', fresh, false), fresh)).toBe(NONE)
  })
})

describe('the row under the pointer', () => {
  // Blocks above the pointer, nearest first: a row at 400 (40 tall), a row at 360, a head at 328.
  const was = [{ top: 400, height: 40 }, { top: 360, height: 40 }, { top: 328, height: 32 }]
  it('stays when nothing above the pointer changes (a row below it slides up)', () => {
    expect(anchorShift(was, [...was])).toBe(0)
  })
  it('stays when a block above grows or shrinks: the list scrolls by as much', () => {
    // The head grows by 24: everything below it is 24 lower; scroll down 24.
    expect(anchorShift(was, [{ top: 424, height: 40 }, { top: 384, height: 40 }, { top: 328, height: 56 }])).toBe(24)
    // The nearest row loses its chips (64 to 40 would be -24).
    expect(anchorShift(was, [{ top: 400, height: 16 }, was[1], was[2]])).toBe(-24)
  })
  it('stays when the block just above it leaves: the list scrolls back by its height', () => {
    // A date heading over the deleted row, gone with it.
    expect(anchorShift(was, [null, was[1], was[2]])).toBe(-40)
    expect(anchorShift(was, [null, null, was[2]])).toBe(-80)
  })
  it('adds a change further up to the blocks that left', () => {
    expect(anchorShift(was, [null, { top: 340, height: 40 }, { top: 328, height: 12 }])).toBe(-60)
  })
  it('with every block above gone, scrolls back by all of them', () => {
    expect(anchorShift(was, [null, null, null])).toBe(-112)
  })
  it('with nothing above the pointer, never scrolls', () => {
    expect(anchorShift([], [])).toBe(0)
  })
})
