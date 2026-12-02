// One check of a mail list on screen against the server (list-integrity.spec.ts).
// After an action and its refetches settle, every list on screen must agree with the server:
//  - its range text ("11–20 of 43") counts what the server lists, and the rows on screen are those
//    rows (the page of the range, or the first `cap` rows of a capped section);
//  - a list that has rows never shows an empty page, and no row appears twice in one list;
//  - a section head's count is the section's total;
//  - each tab's badge is the server's number for that tab.
import type { APIRequestContext, Locator, Page } from '@playwright/test'
import { expect } from './fixtures'

export interface ListOnScreen {
  /** For messages. */
  name: string
  /** The API parameters of the list (view, q, layout, tab, sec), without limit and cursor. */
  api: Record<string, string>
  /** Where its rows are. */
  rows: Locator
  /** Its range text ("1–10 of 43"), for a paged list. */
  range?: Locator
  /** Its section head's count, when it has one. */
  headCount?: Locator
  /** A capped section: the first `cap` rows show (more after "Show more"). */
  cap?: number
}

export interface ScreenCheck {
  lists: ListOnScreen[]
  /** The layout whose tab badges to check, when tabs show. */
  layout?: string
}

async function serverIds(request: APIRequestContext, api: Record<string, string>): Promise<number[]> {
  const ids: number[] = []
  let cursor: string | null = null
  for (;;) {
    const r = await request.get('/api/v1/conversations', { params: { ...api, limit: 200, ...(cursor ? { cursor } : {}) } })
    expect(r.ok(), await r.text()).toBeTruthy()
    const body = (await r.json()) as { items: { id: number }[]; next_cursor: string | null }
    ids.push(...body.items.map((c) => c.id))
    cursor = body.next_cursor
    if (!cursor) return ids
  }
}

const num = (s: string) => Number(s.replace(/[^\d]/g, ''))

/** The range text as numbers: [first, last, total]; [0, 0, total] for "0 of N". */
export function parseRange(text: string): [number, number, number] | null {
  const m = text.match(/([\d,.\s]+)\s*[–-]\s*([\d,.\s]+)\s+of\s+([\d,.\s]+)/)
  if (m) return [num(m[1]), num(m[2]), num(m[3])]
  const z = text.match(/^\s*0\s+of\s+([\d,.\s]+)/)
  return z ? [0, 0, num(z[1])] : null
}

/** What is wrong on screen now (empty when the screen agrees with the server). */
export async function problems(page: Page, check: ScreenCheck): Promise<string[]> {
  const out: string[] = []
  for (const l of check.lists) {
    const want = await serverIds(page.request, l.api)
    const shown = (await l.rows.evaluateAll((els) => els.map((e) => Number(e.getAttribute('data-id'))))).filter((n) => n > 0)
    if (new Set(shown).size !== shown.length) out.push(`${l.name}: a row shows twice (${shown.join(',')})`)
    if (want.length > 0 && shown.length === 0) out.push(`${l.name}: no rows on screen, the server lists ${want.length}`)
    if (l.headCount && want.length > 0) {
      const t = (await l.headCount.count()) ? num(await l.headCount.innerText()) : 0
      if (t !== want.length) out.push(`${l.name}: head count ${t}, the server lists ${want.length}`)
    }
    let expected: number[]
    if (l.range) {
      const text = (await l.range.innerText()).trim()
      const r = parseRange(text)
      if (!r) {
        out.push(`${l.name}: range text "${text}" unreadable`)
        continue
      }
      const [first, last, total] = r
      if (total !== want.length) out.push(`${l.name}: range "${text}" but the server lists ${want.length}`)
      if (first === 0 && want.length > 0) out.push(`${l.name}: range "${text}" (an empty page) while the server lists ${want.length}`)
      if (first > 0 && last - first + 1 !== shown.length) out.push(`${l.name}: range "${text}" but ${shown.length} rows show`)
      expected = first > 0 ? want.slice(first - 1, last) : []
    } else {
      expected = want.slice(0, l.cap ?? want.length)
    }
    const missing = expected.filter((id) => !shown.includes(id))
    const extra = shown.filter((id) => !expected.includes(id))
    if (missing.length || extra.length) {
      const name = async (id: number) => {
        const r = await page.request.get(`/api/v1/conversations/${id}`)
        const c = r.ok() ? ((await r.json()) as { conversation: { subject: string; label_ids: number[] } }).conversation : null
        return c ? `${id} "${c.subject}" labels ${c.label_ids.join('/')}` : `${id} (${r.status()})`
      }
      out.push(`${l.name}: rows differ from the server (missing ${(await Promise.all(missing.map(name))).join(', ') || '-'}; `
        + `extra ${(await Promise.all(extra.map(name))).join(', ') || '-'}; on screen ${shown.length}, page ${JSON.stringify(expected.length)})`)
    }
  }
  if (check.layout) {
    const r = await page.request.get(`/api/v1/layouts/${check.layout}/counts`)
    const counts = (await r.json()) as Record<string, number>
    const lay = ((await (await page.request.get('/api/v1/layouts')).json()) as { layouts: { id: string; tabs: { id: string; name: string; badge: string }[] }[] })
      .layouts.find((x) => x.id === check.layout)!
    for (const t of lay.tabs) {
      if (t.badge !== 'unread') continue
      const pill = page.getByRole('tab').filter({ hasText: t.name }).locator('[data-indicator="unread"]')
      const shownN = (await pill.count()) ? num(await pill.first().innerText()) : 0
      if (shownN !== (counts[t.id] ?? 0)) out.push(`tab ${t.name}: badge ${shownN}, the server says ${counts[t.id] ?? 0}`)
    }
  }
  return out
}

/** Waits until the screen agrees with the server (refetches and count events settle). */
export async function expectConsistent(page: Page, check: ScreenCheck, step: string, timeout = 10_000) {
  let last: string[] = []
  await expect.poll(async () => {
    last = await problems(page, check)
    return last
  }, { message: `${step}: the screen disagrees with the server`, timeout, intervals: [250, 500, 1000] }).toEqual([])
}
