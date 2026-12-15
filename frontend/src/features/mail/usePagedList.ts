import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { conversationsQuery, useConversations, type ListParams } from '../../api/hooks'
import { formatRange } from '../../lib/format'
import type { ConversationSummary } from '../../api/types'
import { NONE, SPARE_ROWS, cursorAfter, goneBut, shownRows, useSteadyRows, withSpares } from './listRows'

function readStack(storageKey: string | undefined, key: string): (string | null)[] {
  if (!storageKey) return [null]
  try {
    const raw = sessionStorage.getItem(storageKey)
    if (!raw) return [null]
    const saved = JSON.parse(raw) as { key: string; stack: (string | null)[] }
    return saved.key === key && Array.isArray(saved.stack) && saved.stack.length ? saved.stack : [null]
  } catch {
    return [null]
  }
}

/** A cursor's place in the list (its date and conversation), without the total it also holds. */
function placeOf(cursor: string | null | undefined): string {
  if (!cursor) return ''
  try {
    const parts = JSON.parse(atob(cursor.replace(/-/g, '+').replace(/_/g, '/'))) as unknown[]
    return JSON.stringify(parts.slice(0, 2))
  } catch {
    return cursor
  }
}

function writeStack(storageKey: string | undefined, key: string, stack: (string | null)[]) {
  if (!storageKey) return
  try {
    sessionStorage.setItem(storageKey, JSON.stringify({ key, stack }))
  } catch {
    /* private mode */
  }
}

/** Keyset pagination with a cursor stack so "newer" goes back a page.

  With `storageKey`, the page position survives leaving the list (opening a conversation and
  coming back), for the browser session. While a different list's data is still showing as a
  placeholder (a view or search change that is loading or failed), `items` is empty and
  `loading` is true, so rows from another view never appear under the new one.

  `spares` (listRows.ts): the list holds rows beyond the `limit` it shows, and they take the place
  of rows that leave until the refetch. 'tail' fetches them in the same request (limit + spares);
  the server's next cursor then points past the spares, so such a list does not page (a capped
  inbox section). 'ahead' fetches them as a small list of its own from the page's next cursor, so
  the page's request, its cursor and the cursor stack stay as they were (a paged list). `items`
  is what the list shows; `pool` adds the spares, for callers that insert the held row first. */
export function usePagedList(params: Omit<ListParams, 'cursor'>, enabled = true, storageKey?: string, spares: 'tail' | 'ahead' | null = null) {
  const show = params.limit ?? 50
  const fetchParams = spares === 'tail' ? { ...params, limit: show + SPARE_ROWS } : params
  const key = JSON.stringify(params)
  const [state, setState] = useState<{ key: string; stack: (string | null)[] }>(() => ({ key, stack: readStack(storageKey, key) }))
  // Reset when the params change (derived state instead of an effect).
  const stack = useMemo(() => (state.key === key ? state.stack : readStack(storageKey, key)), [state, key, storageKey])
  if (state.key !== key) setState({ key, stack })

  const set = useCallback(
    (next: (string | null)[]) => {
      setState({ key, stack: next })
      writeStack(storageKey, key, next)
    },
    [key, storageKey],
  )

  const cursor = stack[stack.length - 1]
  const query = useConversations({ ...fetchParams, cursor }, enabled)
  // Which list the data on screen belongs to (placeholder data may be another view's).
  const shownKey = useRef<string | null>(null)
  if (query.data && !query.isPlaceholderData) shownKey.current = key
  const foreign = query.isPlaceholderData && shownKey.current !== key
  const data = foreign ? undefined : query.data
  const pageItems = useMemo(() => data?.items ?? [], [data])
  const page = stack.length - 1
  const limit = show
  // The range counts the rows on screen: while the next page loads, those are still the page
  // before it ("11–20 of 25" over page 1's rows let Select all take page 1's rows, 28 Nov 2026).
  const shownPage = useRef(0)
  if (data && !query.isPlaceholderData) shownPage.current = page
  const start = (query.isPlaceholderData && data ? shownPage.current : page) * limit
  const total = data?.total ?? 0

  // While a page loads, the rows on screen are the previous page's (placeholder data), and so is
  // their next cursor: a second Older then would add that cursor again and count a page that is
  // not there ("51–56 of 56" on a list of 46, 28 Nov 2026). Older waits for the page's own answer.
  const pageNext = query.isPlaceholderData ? null : (data?.next_cursor ?? null)
  // The spares of a paged list: the first rows of the next page, from the page's own cursor. Only
  // their own answer counts (placeholder rows may be another list's or another page's).
  const ahead = useConversations({ ...params, cursor: pageNext, limit: SPARE_ROWS }, enabled && spares === 'ahead' && !!pageNext)
  const spareItems = useMemo(
    () => (spares === 'ahead' && pageNext && ahead.data && !ahead.isPlaceholderData ? ahead.data.items : []),
    [spares, pageNext, ahead.data, ahead.isPlaceholderData],
  )
  // The rows as they show (listRows.ts useSteadyRows: a change waits while the pointer moves over
  // the list, and the rows it removes show as gone), then the ones on screen. The rows of the page
  // before, shown while a page loads, are another list: the page's own rows replace them at once,
  // also under the pointer (Older was clicked there), and Older never counts from them.
  const steady = useSteadyRows(`${key}\u0000${cursor ?? ''}${query.isPlaceholderData ? '\u0000before' : ''}`, useMemo(() => withSpares(pageItems, spareItems), [pageItems, spareItems]))
  const pool = steady.rows
  const items = useMemo(() => shownRows(pool, show), [pool, show])
  const live = useMemo(() => (steady.gone.size ? items.filter((c) => !steady.gone.has(c.id)) : items), [items, steady.gone])
  // Older starts right after the rows on screen (listRows.ts cursorAfter): spares that took the
  // places of rows that left are on this page, not the next one. The rows a caller shows (the
  // held row put in) get their own cursor from shownList. A list of 'tail' spares does not page.
  const pageCursor = spares === 'tail' ? null : pageNext
  const push = useCallback((c: string) => set([...stack, c]), [stack, set])
  const nextCursor = useMemo(() => cursorAfter(items, pageCursor), [items, pageCursor])
  const next = useCallback(() => {
    if (nextCursor) push(nextCursor)
  }, [nextCursor, push])
  const prev = useCallback(() => {
    if (stack.length > 1) set(stack.slice(0, -1))
  }, [stack, set])
  const reset = useCallback(() => set([null]), [set])
  // A later page whose rows are all gone (deleted, archived, moved to another tab, or a saved
  // position that no longer holds anything) goes back a page instead of showing an empty list
  // under "0 of 59" (28 Nov 2026). Only once its own answer is in, not while it loads.
  const emptied = page > 0 && !!data && !query.isPlaceholderData && !query.isFetching && pageItems.length === 0
  useEffect(() => {
    if (emptied) set(stack.slice(0, -1))
  }, [emptied, stack, set])

  // A later page starts after the last row of the page before it, as that page was when Older was
  // pressed. When the list changes (new mail above, a conversation moving up with a reply, rows
  // gone from an earlier page), that row is no longer the 10th, 20th…: a row slid from page 1 to
  // page 2 showed on neither (28 Nov 2026). So each change to the page on screen fetches the pages
  // before it again and moves the cursors to where those pages end now.
  const qc = useQueryClient()
  const seenAt = useRef<{ key: string; at: number } | null>(null)
  const at = data && !query.isPlaceholderData ? query.dataUpdatedAt : 0
  useEffect(() => {
    if (!at || page === 0) {
      seenAt.current = at ? { key: JSON.stringify(stack), at } : null
      return
    }
    const here = JSON.stringify(stack)
    const before = seenAt.current
    seenAt.current = { key: here, at }
    // The first answer for this page is where Older left it; only a later refetch is a change.
    if (!before || before.key !== here || before.at === at) return
    let gone = false
    void (async () => {
      const fresh: (string | null)[] = [null]
      for (let k = 1; k <= page; k++) {
        const prevPage = await qc.fetchQuery({ ...conversationsQuery({ ...fetchParams, cursor: fresh[k - 1] }), staleTime: 0 })
        if (!prevPage.next_cursor) break
        fresh.push(prevPage.next_cursor)
      }
      if (gone) return
      if (fresh.length - 1 < page || fresh.some((c, i) => placeOf(c) !== placeOf(stack[i]))) set(fresh)
    })().catch(() => { /* offline: the page stays as it is */ })
    return () => {
      gone = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- runs per answer; params and stack are read as they are then
  }, [at])

  return {
    query,
    /** The rows on screen (at most `show`). */
    items,
    /** The rows on screen and the spares behind them. */
    pool,
    /** Rows on screen that a waiting change removes (listRows.ts): shown as gone. */
    gone: steady.gone,
    /** The rows on screen that are not gone: the ones Select all, the keyboard and counts use. */
    live,
    /** The page's own next cursor (null for a list that does not page), and a step to a cursor:
     *  for shownList. */
    pageCursor,
    push,
    /** The cursor of the page on screen (null on the first page). */
    cursor,
    /** The list pages (not a capped section with its spares in the same request). */
    pages: spares !== 'tail',
    /** The rows are the page's own answer (not another page's, shown while it loads). */
    settled: !!data && !query.isPlaceholderData,
    /** How many rows the list shows. */
    show,
    total,
    /** The total stopped at the server's cap (the list holds more). */
    capped: !!data?.total_capped,
    page,
    start,
    /** True while nothing for these params is known yet (first load, or another view's data). */
    loading: query.isLoading || (foreign && query.isFetching),
    /** Nothing for these params is known and the request waits for the network (offline). */
    waiting: !data && query.fetchStatus === 'paused',
    error: query.isError ? (query.error as Error) : null,
    rangeText: formatRange(start, items.length, Math.max(total, start + items.length), !!data?.total_capped),
    canPrev: stack.length > 1,
    canNext: !!nextCursor,
    next,
    prev,
    reset,
  }
}

export type PagedList = ReturnType<typeof usePagedList>

/** `list` as it shows `pool` (its rows with the held row put in): the rows on screen, the gone
 *  ones among them (not `keep`, the held row) and Older from the last of them (listRows.ts
 *  cursorAfter). Rows the held row pushed off screen start the next page. Each part stays the
 *  same while its inputs do. */
export function useShownList(list: PagedList, pool: ConversationSummary[], keep?: number | null): PagedList {
  const { show, gone: listGone, pageCursor, pages, push, settled } = list
  const items = useMemo(() => shownRows(pool, show), [pool, show])
  const gone = useMemo(() => (listGone.size ? goneBut(listGone, keep) : NONE), [listGone, keep])
  const live = useMemo(() => (gone.size ? items.filter((c) => !gone.has(c.id)) : items), [items, gone])
  const here = list.cursor
  const cursor = useMemo(() => {
    // Rows of the page itself off screen (the held row took a place) only matter on its own
    // answer: rows past the server's last one are spares, and placeholder rows another page's.
    const c = cursorAfter(items, pageCursor, pages && settled && pool.length > items.length)
    // Never the page on screen again (rows of another page still showing): the server's cursor.
    return c && here && placeOf(c) === placeOf(here) ? pageCursor : c
  }, [items, pageCursor, pages, settled, pool.length, here])
  const next = useCallback(() => {
    if (cursor) push(cursor)
  }, [cursor, push])
  return { ...list, items, gone, live, canNext: !!cursor, next }
}
