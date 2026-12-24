// The change-log cursor behind the live stream's catch-up (GET /changes): what changed while the
// stream was down. A new tab starts at the head of the log; a cursor the server pruned (reset)
// or a failed request refreshes everything.
import type { Changes } from './types'

export type ChangesGet = (params: { since: number } | { head: 1 }) => Promise<Changes>
export interface CatchUp {
  cursor: number | null
  /** The kinds of thing that changed, or 'all' for a full refresh. */
  entities: Set<string> | 'all'
}

/** At most this many pages (500 changes each) per catch-up; the next one goes on from there. */
const PAGES = 10

export async function catchUpChanges(get: ChangesGet, cursor: number | null): Promise<CatchUp> {
  try {
    if (cursor == null) return { cursor: (await get({ head: 1 })).cursor, entities: new Set() }
    const entities = new Set<string>()
    let more = true
    for (let n = 0; more && n < PAGES; n++) {
      const c = await get({ since: cursor })
      if (c.reset) return { cursor: (await get({ head: 1 })).cursor, entities: 'all' }
      cursor = c.cursor
      for (const x of c.changes) entities.add(x.entity)
      more = c.more
    }
    return { cursor, entities }
  } catch {
    return { cursor: null, entities: 'all' }
  }
}
