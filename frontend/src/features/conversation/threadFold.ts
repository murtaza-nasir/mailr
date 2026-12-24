/** Which messages of a long thread stay in view: the first `head`, the last `tail`, and every
 *  message in `keep` (unread ones, the one a link points at). Runs of other messages fold behind
 *  one "N older messages" pill each; a run of one message is shown, since its pill would take the
 *  same room. */
export type Folded<M> = M | { fold: M[] }

export function foldThread<M extends { id: number }>(messages: M[], keep: Set<number>, head = 1, tail = 2): Folded<M>[] {
  if (messages.length <= head + tail + 1) return messages
  const out: Folded<M>[] = []
  let run: M[] = []
  const flush = () => {
    if (run.length === 1) out.push(run[0])
    else if (run.length) out.push({ fold: run })
    run = []
  }
  messages.forEach((m, i) => {
    if (i < head || i >= messages.length - tail || keep.has(m.id)) {
      flush()
      out.push(m)
    } else run.push(m)
  })
  flush()
  return out
}

export function isFold<M>(x: Folded<M>): x is { fold: M[] } {
  return typeof x === 'object' && x !== null && 'fold' in x
}
