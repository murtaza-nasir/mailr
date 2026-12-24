// The conversations this tab changed a moment ago (a mail action). The action refetches the lists
// itself when it ends, so the server's change event for the same conversations, arriving a moment
// later, need not refetch them again (api/events.ts).

export function ownChanges(windowMs: number) {
  const at = new Map<number, number>()
  return {
    note(ids: Iterable<number>, now = Date.now()) {
      for (const id of ids) at.set(id, now)
      if (at.size > 500) for (const [id, t] of at) if (now - t > windowMs) at.delete(id)
    },
    /** Every conversation named was changed by this tab within the window. */
    all(ids: Set<number> | 'all', now = Date.now()): boolean {
      if (ids === 'all' || ids.size === 0) return false
      for (const id of ids) {
        const t = at.get(id)
        if (t === undefined || now - t > windowMs) return false
      }
      return true
    },
  }
}

export const ownConversationChanges = ownChanges(5000)
