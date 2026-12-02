// Opening a draft the assistant wrote: from a reply's "Open draft" button, and by itself when a
// reply on screen creates one (a task such as "write to … about …": the draft opens in a compose
// window instead of waiting in Drafts, 28 Nov 2026).
import { api } from '../../../api/client'
import type { ComposePayload } from '../../../api/types'
import { t as tr } from '../../../i18n'
import { focusOpen } from '../../../lib/live/editors'
import { useCompose } from '../../../stores/compose'
import { toastError } from '../../../stores/ui'

export interface DraftToOpen {
  payload: ComposePayload
  draftId: number | null
}

/** The live draft, not the copy the reply was made with; a window or reply that has it open comes
 *  forward instead of a second one (one window per draft). */
export async function openAssistantDraft(card: DraftToOpen, conversationId: number | null): Promise<void> {
  const st = useCompose.getState()
  if (card.draftId == null) {
    st.open({ payload: card.payload, conversationId })
    return
  }
  // ACT draft.open @web.panel
  if (st.windows.some((w) => w.draftId === card.draftId) || focusOpen('draft', card.draftId)) {
    st.open({ draftId: card.draftId })
    return
  }
  try {
    const got = await api.get<{ payload: ComposePayload; version?: number | null }>(`/drafts/${card.draftId}`)
    st.open({ draftId: card.draftId, payload: got.payload, version: got.version ?? null, conversationId })
  } catch (e) {
    toastError(e, tr('rail.assistant.assistantPanel.couldNotOpenTheDraft'))
  }
}
