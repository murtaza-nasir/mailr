/** Abort the stream held in `ref` after `ms`, but only if it is still the same stream: a Stop
 *  whose turn ended at once must not abort the next turn, which has a controller of its own. */
export function abortLater(ref: { current: AbortController | null }, ms: number): ReturnType<typeof setTimeout> {
  const ac = ref.current
  return setTimeout(() => {
    if (ac && ref.current === ac) ac.abort()
  }, ms)
}
