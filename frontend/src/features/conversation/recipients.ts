/** The user's own addresses (account, identities, the addresses identities receive for), lower
 *  case, so a message header can say "me" for them as the list does. */
export function ownAddresses(me: { user?: { email?: string } | null; identities?: { email: string; receives?: string[] }[] } | undefined): Set<string> {
  const out = new Set<string>()
  if (me?.user?.email) out.add(me.user.email.toLowerCase())
  for (const i of me?.identities ?? []) {
    out.add(i.email.toLowerCase())
    for (const r of i.receives ?? []) out.add(r.toLowerCase())
  }
  return out
}

/** The first three recipients' names, with "me" (first) for the user's own addresses, once. */
export function recipientNames<A extends { email: string }>(all: A[], mine: Set<string>, meWord: string, name: (a: A) => string): { names: string[]; more: number } {
  const isMine = (a: A) => mine.has(a.email.toLowerCase())
  const others = all.filter((a) => !isMine(a))
  const list = [...(others.length < all.length ? [meWord] : []), ...others.map(name)]
  return { names: list.slice(0, 3), more: Math.max(0, list.length - 3) }
}
