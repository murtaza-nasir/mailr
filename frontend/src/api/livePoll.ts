// A polling interval for data the live stream (api/events.ts) also refreshes: the given pace while
// the stream is down, and only a check every five minutes while it is open.
import { liveCounts } from './liveState'

const SAFETY_NET = 300_000

export function livePoll(ms: number): () => number {
  return () => (liveCounts.open ? Math.max(ms, SAFETY_NET) : ms)
}
