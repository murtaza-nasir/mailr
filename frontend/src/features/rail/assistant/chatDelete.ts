// Deleting a chat with Undo, from the Chats list (ChatList.tsx) and from /delete in the panel: one
// delete queue (chatList.ts createDeleteQueue) and one toast. The chat goes from view at once; the
// DELETE is sent when the toast goes (or the list closes); Undo sends nothing.
import type { QueryClient } from '@tanstack/react-query'
import { api } from '../../../api/client'
import { t as tr } from '../../../i18n'
import { toast } from '../../../stores/ui'
import { CHATS_KEY, createDeleteQueue, type ChatSummary } from './chatList'

export function chatDeleteQueue(qc: QueryClient, setHidden: (id: string, hidden: boolean) => void, deleted?: (id: string) => void) {
  return createDeleteQueue({
    remove: (id) => api.del(`/agent/sessions/${encodeURIComponent(id)}`),
    setHidden,
    deleted: (id) => {
      qc.setQueriesData<ChatSummary[]>({ queryKey: CHATS_KEY }, (list) => list?.filter((c) => c.id !== id))
      deleted?.(id)
    },
    failed: () => toast({ message: tr('rail.assistant.chatList.deleteFailed'), error: true }),
  })
}

/** Hides the chat and offers Undo; returns the toast's id. */
export function deleteWithUndo(queue: ReturnType<typeof chatDeleteQueue>, id: string): number {
  void queue.hide(id)
  return toast({
    message: tr('rail.assistant.chatList.deleted'),
    actionLabel: tr('common.undo'),
    onAction: () => queue.undo(id),
    onGone: () => void queue.commit(id),
  })
}
