/** The assistant's draft edits already put into a compose window, by the stream event's seq. A
 *  stream followed again from its start (a reload, a re-attach) replays every event; an edit whose
 *  seq is at or below the last one applied to that draft is not applied twice. Kept per tab. */
const KEY = 'mailr.agent.draftEditSeq'

type Seen = Record<string, number>

function read(store: Pick<Storage, 'getItem'>): Seen {
  try {
    const v = JSON.parse(store.getItem(KEY) ?? '{}') as unknown
    return v && typeof v === 'object' ? (v as Seen) : {}
  } catch {
    return {}
  }
}

/** True when this edit is new: it is recorded, and the caller applies it. */
export function takeDraftEdit(store: Pick<Storage, 'getItem' | 'setItem'>, session: string, draft: string, seq: number | undefined): boolean {
  if (typeof seq !== 'number' || !session) return true
  const seen = read(store)
  const k = `${session}:${draft}`
  if ((seen[k] ?? 0) >= seq) return false
  seen[k] = seq
  try {
    store.setItem(KEY, JSON.stringify(seen))
  } catch {
    /* private mode: the in-memory stream skip still applies */
  }
  return true
}
