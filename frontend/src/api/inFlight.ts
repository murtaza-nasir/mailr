// Conversation actions on their way to the server (20 Dec 2026). Deleting several conversations
// quickly lost the user's place: the first delete's answer refetched the lists while the second
// was still on its way, the refetch still held the second conversation, and it came back for a
// moment (rows shifted, the reading pane's next conversation changed), then went again with the
// second answer. Opening the next conversation (its mark-as-read) did the same.
//
// Two rules keep the lists as the user left them while actions are under way:
// - A list answer that arrives while an action is on its way shows that action applied: a row it
//   removes stays out, a row it changes (read, starred) keeps the change (api/hooks.ts
//   overlayRequests, in conversationsQuery). A failed action takes its row back with the refetch
//   after it.
// - The lists and labels are fetched again once, when the last action of a quick run has its
//   answer, not after each one (api/hooks.ts act). An action without an answer after
//   STALE_MS no longer holds that fetch back, so one request that never answers cannot stop the
//   lists from refreshing.

import type { ActionRequest } from './types'

/** How long an action without an answer holds back the refetch of the others. */
export const STALE_MS = 20_000

let next = 0
const started = new Map<number, number>()
const applied = new Map<number, ActionRequest>()

export interface Flight {
  /** The action has its answer (or failed). True when no other action is still on its way. */
  end: () => boolean
}

/** An action whose change shows on screen waits for its answer. `req`: the change list answers
 *  must keep applied until then (null for an action whose rows are not in the lists, such as one
 *  on messages). */
export function beginFlight(req: ActionRequest | null, now: () => number = Date.now): Flight {
  const id = ++next
  started.set(id, now())
  if (req) applied.set(id, req)
  return {
    end: () => {
      started.delete(id)
      applied.delete(id)
      const t = now()
      for (const at of started.values()) if (t - at < STALE_MS) return false
      return true
    },
  }
}

/** The changes of the actions on their way, oldest first. */
export function flightRequests(): ActionRequest[] {
  return [...applied.values()]
}

/** How many actions are on their way. */
export function flightsRunning(): number {
  return started.size
}
