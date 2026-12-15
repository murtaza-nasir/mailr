// The user's own changes to the mail lists (15 Dec 2026). While one is under way, and for half a
// second after the refetch that follows it, a change to a list is the user's doing: it shows at
// once, even under the pointer (features/mail/listRows.ts holds back the others).

/** How long after an action's refetch its changes still count as the user's own. */
export const USER_CHANGE_GRACE_MS = 500

let running = 0
let endedAt = -Infinity

/** An action of the user's starts; call the returned function once its refetch is done. */
export function beginUserChange(): () => void {
  running++
  let ended = false
  return () => {
    if (ended) return
    ended = true
    running--
    endedAt = Date.now()
  }
}

/** True while an action of the user's is under way, or ended less than the grace time ago. */
export function userChanging(now = Date.now()): boolean {
  return running > 0 || now - endedAt < USER_CHANGE_GRACE_MS
}
