// Several lists' first pages in one request (GET /conversation-lists). The inbox fetches its other
// tabs ahead (features/mail/MailList.tsx); asked for one GET /conversations each, a start sent one
// request per tab. Lists asked for in the same moment now go together; each caller still gets its
// own page, or the error GET /conversations would have given. A single list goes alone, as a plain
// GET /conversations.
//
// Each list is named by the address of its own GET /conversations, so the service worker can keep
// every page under that address for offline use (public/sw.js), as if it had been asked alone.

import { ApiError, request } from './client'
import type { ConversationPages, ConversationSummary, Page } from './types'

/** At most this many lists in one request (MAX_LISTS in backend api/mail_read.py). */
export const MAX_LISTS = 24

interface Waiting {
  address: string
  resolve: (page: Page<ConversationSummary>) => void
  reject: (e: unknown) => void
}

let waiting: Waiting[] = []

/** The page of one GET /conversations address (from buildUrl), asked for together with the other
 *  lists asked for in the same moment. */
export function batchedListPage(address: string): Promise<Page<ConversationSummary>> {
  return new Promise((resolve, reject) => {
    waiting.push({ address, resolve, reject })
    if (waiting.length === 1) setTimeout(flush, 0)
  })
}

function flush() {
  const all = waiting
  waiting = []
  for (let i = 0; i < all.length; i += MAX_LISTS) void send(all.slice(i, i + MAX_LISTS))
}

/** The request for a group of lists: the plain address for one, GET /conversation-lists for more. */
export function batchAddress(addresses: string[]): string {
  if (addresses.length === 1) return addresses[0]
  const qs = new URLSearchParams()
  for (const a of addresses) qs.append('u', a)
  return `/api/v1/conversation-lists?${qs.toString()}`
}

async function send(group: Waiting[]) {
  try {
    if (group.length === 1) {
      group[0].resolve(await request<Page<ConversationSummary>>(group[0].address))
      return
    }
    const { results } = await request<ConversationPages>(batchAddress(group.map((w) => w.address)))
    group.forEach((w, i) => {
      const r = results[i]
      if (r?.page) w.resolve(r.page as unknown as Page<ConversationSummary>)
      else w.reject(new ApiError(r?.status ?? 500, r?.detail ?? '', r?.detail))
    })
  } catch (e) {
    for (const w of group) w.reject(e)
  }
}
