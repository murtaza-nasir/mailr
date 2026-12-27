// "Always display images from" this sender: the senders saved to the account (setting
// `images_from`, so every device has them), and whether a message's remote images show when it
// opens. Apart from MessageBody.tsx, so the list's prefetch (prefetch.ts) can ask for the same body
// the reader will without loading the reader. Senders this browser kept before the setting
// existed are added to the account once (mergeLocalTrusted).

export function imagesAllowedByDefault(setting: 'always' | 'ask' | 'never' | undefined, spam: boolean, trustedSender: boolean): boolean {
  if (spam || setting === 'never') return false
  return setting !== 'ask' || trustedSender
}

const LOCAL_KEY = 'mailr.imagesAllowed'
const trustedSenders = new Set<string>()
let fromAccount: readonly string[] | undefined

/** The account's list, as the settings give it; called wherever the settings are read. */
export function syncTrusted(list: readonly string[] | undefined) {
  if (!list || list === fromAccount) return
  fromAccount = list
  trustedSenders.clear()
  for (const s of list) trustedSenders.add(s.toLowerCase())
}

/** The senders this browser kept on its own, not yet in the account's list (to save once), and
 *  the local copy then goes. */
export function mergeLocalTrusted(store: Pick<Storage, 'getItem' | 'removeItem'>, account: readonly string[]): string[] | null {
  let local: string[]
  try {
    local = (JSON.parse(store.getItem(LOCAL_KEY) ?? '[]') as unknown[]).filter((x): x is string => typeof x === 'string')
  } catch {
    return null
  }
  if (!local.length) return null
  try {
    store.removeItem(LOCAL_KEY)
  } catch {
    /* private mode */
  }
  const have = new Set(account.map((a) => a.toLowerCase()))
  const add = local.map((s) => s.toLowerCase()).filter((s) => /^[^@\s]+@[^@\s]+$/.test(s) && !have.has(s))
  return add.length ? [...account, ...add].slice(-500) : null
}

/** The list with `email` added (the newest 500 kept), for the settings patch. */
export function withTrusted(list: readonly string[] | undefined, email: string): string[] {
  const e = email.toLowerCase()
  trustedSenders.add(e)
  return [...(list ?? []).filter((x) => x.toLowerCase() !== e), e].slice(-500)
}

/** Whether a message's remote images show when it opens (the setting, Spam, "Always display images
 *  from" this sender). The list's prefetch asks for the same body the reader will (prefetch.ts). */
export function imagesShownByDefault(setting: 'always' | 'ask' | 'never' | undefined, spam: boolean, sender: string): boolean {
  return imagesAllowedByDefault(setting, spam, trustedSenders.has(sender.toLowerCase()))
}
