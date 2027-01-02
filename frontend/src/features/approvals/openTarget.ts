// What an approval card is about (agent/present.py open_target): the item its heading opens. The
// server names the item, not a route; the app's own paths are built here (lib/views, lib/routes).

import { eventPath, notePath, taskPath } from '../../lib/routes'
import { mailPath } from '../../lib/views'

/** The server's `open` on a card. Older servers send none; a kind this app does not know opens nothing. */
export interface ApprovalOpen {
  kind: string
  id: number | string
  /** A draft's conversation. */
  conversation_id?: number | null
  /** An event's occurrence, when the request is about one. */
  occurrence?: string | null
}

/** The email a new reply or forward answers, while its draft is not saved (agent/present.py reply_target). */
export interface ApprovalReplyTo {
  kind: 'conversation'
  id: number
  subject: string
  forward: boolean
}

/**
 * The in-app path of the item, or null. A draft's path is its conversation in Drafts (a click opens
 * the draft itself in a compose window; this path is for a new tab).
 */
export function openPath(o: ApprovalOpen | null | undefined): string | null {
  if (!o || o.id === '' || o.id == null) return null
  switch (o.kind) {
    case 'conversation':
      return typeof o.id === 'number' ? mailPath('all', o.id) : null
    case 'draft':
      return mailPath('drafts', o.conversation_id ?? null)
    case 'task':
      return taskPath(String(o.id))
    case 'event':
      return eventPath(String(o.id), o.occurrence ?? '')
    case 'note':
      return notePath(String(o.id))
    default:
      return null
  }
}
