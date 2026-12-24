/** How long to wait before asking again for a summary that is still being written: 3 s, 6 s,
 *  12 s, … (at most 30 s apart), and no more after two minutes (the card then offers Retry). */
export const SUMMARY_WAIT_MS = 120_000

export function nextSummaryPoll(elapsedMs: number, polls: number): number | false {
  if (elapsedMs >= SUMMARY_WAIT_MS) return false
  return Math.min(3000 * 2 ** Math.max(0, polls), 30_000)
}
