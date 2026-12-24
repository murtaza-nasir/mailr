/** The sender rows of one move in a mail review card: grouped by address, so two senders with the
 *  same display name ("Amazon", "noreply") get a row each and "Always …" covers the right one. */
interface Groupable { id: number; from: string; email?: string; orig: string }

export interface SenderGroup<I extends Groupable> {
  key: string
  from: string
  email?: string
  /** The row's conversations now in this move. */
  items: I[]
  /** The sender's conversations the review proposed for this move. */
  all: I[]
  /** Another row of the move has the same name: the row shows its address too. */
  sameName: boolean
}

export const senderKey = (it: { from: string; email?: string }): string => (it.email ?? '').trim().toLowerCase() || it.from

export function groupSenders<I extends Groupable>(its: I[], everything: I[], move: string): SenderGroup<I>[] {
  const rows = new Map<string, SenderGroup<I>>()
  for (const it of its) {
    const key = senderKey(it)
    let g = rows.get(key)
    if (!g) rows.set(key, (g = { key, from: it.from, email: it.email, items: [], all: [], sameName: false }))
    g.items.push(it)
  }
  for (const it of everything) if (it.orig === move) rows.get(senderKey(it))?.all.push(it)
  const names = new Map<string, number>()
  for (const g of rows.values()) names.set(g.from, (names.get(g.from) ?? 0) + 1)
  for (const g of rows.values()) g.sameName = (names.get(g.from) ?? 0) > 1
  return [...rows.values()].sort((a, b) => b.items.length - a.items.length || a.from.localeCompare(b.from) || a.key.localeCompare(b.key))
}
