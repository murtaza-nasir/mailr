// The rows a mail list shows: spare rows behind the ones on screen, and a list that keeps still
// under the pointer (15 Dec 2026).
//
// Spare rows. A capped inbox section ("Promotions 5" showing 3) used to fetch exactly the rows it
// showed. A deleted or archived row left at once, but the row that took its place came only with
// the refetch after the server's answer, 1–3 s later: rows (and sometimes a date heading) were
// then inserted, everything below moved, and the next click landed on the wrong row. Each list now
// fetches a few rows more than it shows. They stay hidden until rows leave, and then the next of
// them shows in the same frame, so the section keeps its height.
//
// A still list. A refetch that the user did not cause (new mail, a change on another device, a
// background refetch) and that adds, removes or reorders rows waits while the pointer moves over
// the list. It shows once the pointer leaves the list or has been still for about a second. The
// user's own actions, and the refetch right after each of them, show at once.
//
// Gone rows. While a change waits, a row it removes (deleted or moved on another device) keeps
// its place but shows as gone: faded, struck through, and out of reach of clicks, the keyboard,
// the selection and the section's actions. It closes up when the change shows.
//
// The next page. Older starts right after the rows on screen. Those can differ from the rows the
// server's page ended with: a spare that took a deleted row's place, the open conversation held
// in its place, a row another device removed that waits under the pointer. The cursor is built
// here from the last of them, in the server's own format (15 Dec 2026).

import { useMemo, useRef, useSyncExternalStore } from 'react'
import type { ConversationSummary } from '../../api/types'
import { userChanging } from '../../lib/userChange'

/** Rows fetched beyond the ones a list shows. Ten covers a quick run of deletes, or a selection of
 *  up to ten rows deleted at once, in the 1–3 s before the refetch tops the spares up again. It
 *  adds ten short rows to each answer: the server allows 200 rows per request, and the largest
 *  page is 100. */
export const SPARE_ROWS = 10

/** How long the pointer rests on the list before a waiting change shows. */
export const POINTER_STILL_MS = 1000

type Row = ConversationSummary

/** The page's rows, then the spares that are not on it (the spares' query can still hold a row
 *  the page has since taken in). The same array when there is nothing to add. */
export function withSpares(page: Row[], spares: Row[]): Row[] {
  if (!spares.length) return page
  const on = new Set(page.map((c) => c.id))
  const extra = spares.filter((c) => !on.has(c.id))
  return extra.length ? [...page, ...extra] : page
}

/** The first `count` rows: the ones on screen. The same array when it is short enough. */
export function shownRows<T>(rows: T[], count: number): T[] {
  return rows.length > count ? rows.slice(0, count) : rows
}

/** The cursor of the page after `shown` (the rows on screen, in list order), from the page's own
 *  next cursor `serverNext` (null when the server has no more rows). `hidden`: rows of the page
 *  are kept off screen (the held row took a place), so a page follows even without `serverNext`.
 *
 *  The cursor is what backend api/mail_read.py _encode_cursor writes: URL-safe base64 of JSON
 *  [last date, public conversation id, total, capped, seen]. Every conversation list is in one
 *  order, newest `last_date` first and the conversation id as the tie-break (LIST_ORDER), and a
 *  row's `last_date` and `id` are the very values the server puts in its cursor. The place is the
 *  row last in that order: the oldest date, and among rows of that date the last one on screen
 *  (the public ids do not sort like the server's ids; rows of one date come in the server's
 *  order). The total, capped and seen parts are copied from the server's cursor, so the next page
 *  counts again only when the list changed. When the place is the server's own, its cursor stays
 *  as it is. */
export function cursorAfter(shown: Row[], serverNext: string | null, hidden = false): string | null {
  if (!serverNext && !hidden) return null
  let last: Row | undefined
  let lastAt = Infinity
  for (const c of shown) {
    const at = dateValue(c.last_date)
    if (at <= lastAt) {
      last = c
      lastAt = at
    }
  }
  if (!last) return serverNext
  const parts = serverNext ? decodeCursor(serverNext) : []
  if (!parts) return serverNext
  if (parts.length >= 2 && parts[0] === (last.last_date ?? null) && parts[1] === last.id) return serverNext
  return encodeCursor([last.last_date ?? null, last.id, ...parts.slice(2)])
}

/** A list date as a number that sorts like the server's timestamps: microseconds, the undated
 *  last. */
function dateValue(iso: string | null | undefined): number {
  if (!iso) return -Infinity
  const frac = /\.(\d+)/.exec(iso)?.[1] ?? ''
  const ms = Date.parse(iso.replace(/\.\d+/, ''))
  return Number.isNaN(ms) ? -Infinity : ms * 1000 + Number(frac.padEnd(6, '0').slice(0, 6))
}

function decodeCursor(cursor: string): unknown[] | null {
  try {
    const parts: unknown = JSON.parse(atob(cursor.replace(/-/g, '+').replace(/_/g, '/')))
    return Array.isArray(parts) ? parts : null
  } catch {
    return null
  }
}

function encodeCursor(parts: unknown[]): string {
  return btoa(JSON.stringify(parts)).replace(/\+/g, '-').replace(/\//g, '_')
}

/** The rows of `out` (the rows shown) that `rows` (the list's latest rows) no longer has: a change
 *  that waits removes them. Only rows newer than the oldest of `rows`: an older one may only have
 *  slid past the rows fetched (new mail on top, the next page's spares still loading). The same
 *  empty set when there are none. */
export function goneIds(out: Row[], rows: Row[]): ReadonlySet<number> {
  if (out === rows) return NONE
  const now = new Set(rows.map((c) => c.id))
  const oldest = rows.reduce((m, c) => Math.min(m, dateValue(c.last_date)), Infinity)
  const gone = out.filter((c) => !now.has(c.id) && (!rows.length || dateValue(c.last_date) > oldest)).map((c) => c.id)
  return gone.length ? new Set(gone) : NONE
}

/** `gone` without `keep` (the open conversation, which is held in its place on purpose). */
export function goneBut(gone: ReadonlySet<number>, keep: number | null | undefined): ReadonlySet<number> {
  if (keep == null || !gone.has(keep)) return gone
  const out = new Set(gone)
  out.delete(keep)
  return out.size ? out : NONE
}

export const NONE: ReadonlySet<number> = new Set()

/** Rows as last shown for one list (its key), and the rows they were made from. */
export interface Steady {
  key: string
  rows: Row[]
  out: Row[]
}

function sameOrder(a: Row[], b: Row[]): boolean {
  return a.length === b.length && a.every((c, i) => c.id === b[i].id)
}

/** The rows to show for `rows`, the list's latest rows. With `wait` (the pointer moves over the
 *  list, and the user did not just act), a change that adds, removes or reorders rows waits: the
 *  rows keep their last order, each with its latest state where the new rows still hold it (a
 *  star or read mark from elsewhere shows, nothing moves). Another list (a new key) shows at once. */
export function steadyRows(prev: Steady | null, key: string, rows: Row[], wait: boolean): Row[] {
  if (!prev || prev.key !== key || !wait || sameOrder(prev.out, rows)) return rows
  const now = new Map(rows.map((c) => [c.id, c]))
  const out = prev.out.map((c) => now.get(c.id) ?? c)
  return out.every((c, i) => c === prev.out[i]) ? prev.out : out
}

/** Whether a change to the list waits: the pointer moves over the list, and the user's own
 *  action is not under way (lib/userChange.ts). */
export function changeWaits(pointerBusy: boolean, userBusy: boolean): boolean {
  return pointerBusy && !userBusy
}

// ---------- the pointer over the list ----------

let pointerBusy = false
let stillTimer: ReturnType<typeof setTimeout> | undefined
const subscribers = new Set<() => void>()

function setPointerBusy(v: boolean) {
  if (pointerBusy === v) return
  pointerBusy = v
  subscribers.forEach((f) => f())
}

/** The pointer moved over the mail list (a mouse or a pen; touch has no pointer that rests). */
export function pointerMovedInList(pointerType: string) {
  if (pointerType === 'touch') return
  clearTimeout(stillTimer)
  setPointerBusy(true)
  stillTimer = setTimeout(() => setPointerBusy(false), POINTER_STILL_MS)
}

/** The pointer left the mail list (or the list closed). */
export function pointerLeftList() {
  clearTimeout(stillTimer)
  setPointerBusy(false)
}

function subscribe(f: () => void) {
  subscribers.add(f)
  return () => {
    subscribers.delete(f)
  }
}

/** True while the pointer moves over the mail list (until it leaves or rests for a second). */
export function usePointerBusy(): boolean {
  return useSyncExternalStore(subscribe, () => pointerBusy, () => false)
}

/** The rows of one list (key) to render: see steadyRows. A waiting change shows when the pointer
 *  leaves the list or rests on it. `gone`: the rows shown that the waiting change removes. */
export function useSteadyRows(key: string, rows: Row[]): { rows: Row[]; gone: ReadonlySet<number> } {
  const busy = usePointerBusy()
  const last = useRef<Steady | null>(null)
  const prev = last.current
  // Same rows, same list, same pointer state: the same answer (and the same array) as before.
  const out = prev && prev.key === key && prev.rows === rows && !busy ? rows
    : steadyRows(prev, key, rows, changeWaits(busy, userChanging()))
  if (!prev || prev.key !== key || prev.rows !== rows || prev.out !== out) last.current = { key, rows, out }
  const gone = useMemo(() => goneIds(out, rows), [out, rows])
  return useMemo(() => ({ rows: out, gone }), [out, gone])
}
