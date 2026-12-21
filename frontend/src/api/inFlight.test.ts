// Actions on their way (api/inFlight.ts): list answers that arrive meanwhile keep their change, and
// the lists refetch once, when the last of a quick run has its answer.
import { describe, expect, it } from 'vitest'
import type { ActionRequest, ConversationSummary, Page } from './types'
import { beginFlight, flightRequests, flightsRunning, STALE_MS } from './inFlight'
import { overlayRequests } from './hooks'

const row = (id: number, extra: Partial<ConversationSummary> = {}) => ({ id, unread_count: 1, starred: false, ...extra }) as ConversationSummary
const page = (ids: number[], total = ids.length): Page<ConversationSummary> => ({ items: ids.map((i) => row(i)), total, next_cursor: null }) as Page<ConversationSummary>
const trash = (...ids: number[]) => ({ ids, action: 'trash' }) as ActionRequest

describe('actions on their way', () => {
  it('count until the last one has its answer', () => {
    const a = beginFlight(trash(1))
    const b = beginFlight(trash(2))
    expect(flightsRunning()).toBe(2)
    expect(a.end()).toBe(false)
    expect(a.end()).toBe(false) // ending twice counts once
    expect(flightsRunning()).toBe(1)
    expect(b.end()).toBe(true)
    expect(flightsRunning()).toBe(0)
  })
  it('apply to list answers until their answer', () => {
    const a = beginFlight(trash(1))
    expect(flightRequests()).toEqual([trash(1)])
    a.end()
    expect(flightRequests()).toEqual([])
  })
  it('one without an answer after STALE_MS no longer holds back the refetch', () => {
    let t = 1000
    const now = () => t
    const hung = beginFlight(trash(1), now)
    const b = beginFlight(trash(2), now)
    t += STALE_MS - 1
    const c = beginFlight(trash(3), now)
    expect(b.end()).toBe(false) // the first is still recent
    t += 2
    expect(c.end()).toBe(true) // the first has waited longer than STALE_MS
    expect(flightRequests()).toEqual([trash(1)]) // its change still applies to list answers
    hung.end()
  })
  it('without a change for the lists (an action on messages) only count', () => {
    const m = beginFlight(null)
    expect(flightRequests()).toEqual([])
    expect(m.end()).toBe(true)
  })
})

describe('a list answer with the actions on their way', () => {
  it('leaves out the rows they remove, and counts them out of the total', () => {
    const out = overlayRequests(page([1, 2, 3, 4], 30), { view: 'inbox' }, [trash(2), trash(4)])
    expect(out.items.map((c) => c.id)).toEqual([1, 3])
    expect(out.total).toBe(28)
  })
  it('counts only rows still in the answer (the server may have removed them already)', () => {
    const out = overlayRequests(page([1, 3], 29), { view: 'inbox' }, [trash(2)])
    expect(out.total).toBe(29)
  })
  it('keeps the rows in a list the action does not take them out of', () => {
    // Archived, a conversation stays in All mail (its row keeps its place).
    const out = overlayRequests(page([1, 2]), { view: 'all' }, [{ ids: [2], action: 'archive' } as ActionRequest])
    expect(out.items.map((c) => c.id)).toEqual([1, 2])
  })
  it('keeps a change to a row (read, star) applied', () => {
    const out = overlayRequests(page([1, 2]), { view: 'inbox' }, [{ ids: [2], action: 'read' } as ActionRequest])
    expect(out.items[1].unread_count).toBe(0)
    expect(out.items[0].unread_count).toBe(1)
  })
  it('is the same page when nothing applies', () => {
    const p = page([1, 2])
    expect(overlayRequests(p, { view: 'inbox' }, [])).toBe(p)
    expect(overlayRequests(p, { view: 'inbox' }, [trash(9)])).toBe(p)
  })
})
